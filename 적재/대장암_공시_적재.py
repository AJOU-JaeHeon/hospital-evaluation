"""검증한 심평원 대장암 기관별 공시값을 시범 자료판에 적재한다."""

import argparse
import csv
import hashlib
import io
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from pymysql import MySQLError

from db import ROOT, connect, run_sql_file
from 앱.공시지표 import 공시차수코드, 대상군코드, 자료판번호, 차수명, 항목코드

DEFAULT_CSV = (ROOT.parent / "03_참고자료" / "병원평가_근거" /
               "대장암_병원별_공개자료_확인표.csv")
SCHEMA = ROOT / "설계" / "대장암_공시지표_스키마_초안.sql"
REPORT = "https://www.hira.or.kr/cms/open/04/04/12/2024_7.pdf"
GUIDE = "https://www.hira.or.kr/ra/eval/asmInfo.do?evlCd=17&pgmid=HIRAA030004000000"
READMISSION = "LIC3302"
START, END = date(2022, 7, 1), date(2023, 6, 30)
LOCK_NAME = "colorectal-disclosure-pilot"

# 분자·분모와 적용 조건은 해당 차수의 공식 보고서 부록에 따른다.
METRICS = {
    "LIC2207": (
        "국소 림프절 절제 및 검사율", "과정", "높음",
        "국소 림프절 12개 이상을 절제하고 병리조직검사를 한 환자",
        "해당 대장암 절제술 환자",
        "수술 전 선행요법을 받았거나 수술 전에 확진하지 않은 환자 제외",
        None, 38, 38, Decimal("96.1"),
    ),
    "LIC2213": (
        "수술 후 8주 이내 권고된 보조 항암화학요법 시행률(stageIIb ~ III)", "과정", "높음",
        "절제술 후 8주 이내 권고된 첫 보조항암치료를 시행한 환자",
        "결장암·직장암 Ⅱb~Ⅲ기 적격 절제술 환자",
        "전원, 환자 요인, 선행요법, 완화·병용치료 및 임상시험은 보고서 제외 기준 적용",
        None, 39, 40, Decimal("94.0"),
    ),
    READMISSION: (
        "수술 후 퇴원 30일 이내 재입원율", "결과", "낮음",
        "퇴원 후 30일 안에 같은 기관에 재입원한 적격 환자",
        "대장암 수술 후 퇴원한 적격 환자",
        "계획 입원, 타기관 입원, 암과 무관한 입원, 낮병동, 자의퇴원 뒤 재입원 제외",
        "예측재입원율95상한", 36, 36, None,
    ),
}
FIELDS = {
    "확인일", "기관명", "암호화 요양기호", "기관키 일치", "공개 항목 코드",
    "확인 대상 평가 차수", "평가 대상 시작일", "평가 대상 종료일",
    "기관 상세 확인 연도", "공식 등급", "지표 코드", "지표명",
    "결장암·직장암 구분", "기관 공개비율 (%)", "전체병원 공개비율 (%)",
    "예측재입원율 95% 신뢰구간 상한 (%)", "충족·발생 건수", "평가 대상 건수", "공개 상태", "출처",
}


@dataclass(frozen=True)
class Observation:
    병원키: str
    기관명: str
    지표코드: str
    등급: int
    출처: str
    공시비율: Decimal
    분자건수: int | None
    대상건수: int | None
    예측상한: Decimal | None


@dataclass(frozen=True)
class PilotFile:
    digest: bytes
    checked_on: date
    observations: tuple[Observation, ...]
    excluded: dict[str, str]


def _percentage(value):
    if not value:
        return None
    number = Decimal(value)
    if not number.is_finite() or not (0 <= number <= 100) or number != number.quantize(Decimal("0.0001")):
        raise ValueError("0~100 범위의 공시 비율이 필요합니다")
    return number


def _count(value):
    if not value:
        return None
    if not value.isascii() or not value.isdecimal() or int(value) > 4294967295:
        raise ValueError("집계 건수는 0 이상의 정수여야 합니다")
    return int(value)


def _observation(row, key, code):
    if (row["공개 상태"] != "공식 기관 비율 공개" or row["기관 상세 확인 연도"] != "2022"
            or row["결장암·직장암 구분"] != "대장암 통합 범위로 공개"):
        raise ValueError("상세 차수 또는 대상군을 확인할 수 없습니다")
    if row["공식 등급"] not in {"1등급", "2등급", "3등급", "4등급", "5등급"}:
        raise ValueError("해당 차수의 등급이 필요합니다")
    url = urlsplit(row["출처"])
    params = parse_qs(url.query)
    if (url.scheme != "https" or url.netloc != "www.hira.or.kr" or url.path != "/ra/hosp/hospInfoAjax.do"
            or params.get("ykiho") != [key] or params.get("evlCd") != ["17"]
            or params.get("pageType") != ["EvlDtl"] or params.get("grd") != [row["공식 등급"][0]]):
        raise ValueError("기관과 평가항목에 맞는 심평원 상세 출처가 필요합니다")
    rate = _percentage(row["기관 공개비율 (%)"])
    upper = _percentage(row["예측재입원율 95% 신뢰구간 상한 (%)"])
    if rate is None or (code == READMISSION) != (upper is not None):
        raise ValueError("공시 비율 또는 재입원 비교 기준이 맞지 않습니다")
    if _percentage(row["전체병원 공개비율 (%)"]) != METRICS[code][-1]:
        raise ValueError("심평원 전체병원 기준과 일치하지 않습니다")
    numerator, denominator = _count(row["충족·발생 건수"]), _count(row["평가 대상 건수"])
    if denominator == 0 or (numerator is not None and denominator is not None and numerator > denominator):
        raise ValueError("공개 비율에 대응하는 집계 건수가 맞지 않습니다")
    return Observation(key, row["기관명"], code, int(row["공식 등급"][0]), row["출처"],
                       rate, numerator, denominator, upper)


def read_pilot(path):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    headers = reader.fieldnames or []
    if not FIELDS.issubset(headers) or len(headers) != len(set(headers)):
        raise ValueError("확인표 열 이름이 적재 형식과 맞지 않습니다")
    seen, descriptions, checked = set(), {}, set()
    observations, excluded = [], {}
    for row in reader:
        try:
            if None in row or any(row[name] is None for name in FIELDS):
                raise ValueError("열 개수가 머리글과 다릅니다")
            key, code = row["암호화 요양기호"], row["지표 코드"]
            if not key or not row["기관명"] or row["기관키 일치"] != "확인":
                raise ValueError("확인된 기관 식별자가 필요합니다")
            if (row["공개 항목 코드"] != "17" or row["확인 대상 평가 차수"] != 차수명
                    or row["평가 대상 시작일"] != START.isoformat()
                    or row["평가 대상 종료일"] != END.isoformat()):
                raise ValueError("대상 평가 차수와 기간이 일치하지 않습니다")
            if code not in METRICS or row["지표명"] != METRICS[code][0] or (key, code) in seen:
                raise ValueError("알 수 없거나 중복된 기관별 지표입니다")
            seen.add((key, code))
            description = (row["기관명"], row["공식 등급"], row["공개 상태"], row["출처"])
            if descriptions.setdefault(key, description) != description:
                raise ValueError("같은 기관의 이름·등급·상태·출처가 서로 다릅니다")
            checked.add(date.fromisoformat(row["확인일"]))
            if row["공개 상태"] == "등급제외 · 상세 미제공":
                empty = (
                    "기관 상세 확인 연도", "기관 공개비율 (%)", "전체병원 공개비율 (%)",
                    "예측재입원율 95% 신뢰구간 상한 (%)", "충족·발생 건수", "평가 대상 건수",
                )
                if row["공식 등급"] != "등급제외" or any(row[name] for name in empty):
                    raise ValueError("등급제외 기관의 상세 공시값을 확인해 주세요")
                excluded[key] = row["기관명"]
            else:
                observations.append(_observation(row, key, code))
        except (ValueError, InvalidOperation) as exc:
            reason = str(exc) if isinstance(exc, ValueError) else "공시 비율이 숫자가 아닙니다"
            raise ValueError(f"확인표 {reader.line_num}행 · {reason}") from None
    incomplete = [info[0] for key, info in descriptions.items() if any((key, code) not in seen for code in METRICS)]
    if incomplete:
        raise ValueError("지표가 누락된 기관: " + ", ".join(incomplete))
    if len(checked) != 1 or not observations:
        raise ValueError("한 자료 확인일의 공개 지표가 필요합니다")
    return PilotFile(hashlib.sha256(raw).digest(), checked.pop(), tuple(observations), excluded)


def _verify_institutions(cur, data):
    names = {r.병원키: r.기관명 for r in data.observations} | data.excluded
    marks = ", ".join(["%s"] * len(names))
    cur.execute(
        f"SELECT h.병원키, h.병원명, e.결과구분 FROM 병원 h LEFT JOIN 병원_평가 e "
        f"ON e.병원키=h.병원키 AND e.항목코드=%s WHERE h.병원키 IN ({marks})",
        (항목코드, *names),
    )
    stored = {row["병원키"]: row for row in cur.fetchall()}
    failures = [
        f"{name} ({'기관키 미연결' if key not in stored else '기관명 불일치'})"
        for key, name in names.items() if key not in stored or stored[key]["병원명"] != name
    ]
    failures.extend(
        f"{name} (공식 등급제외 확인 불가)" for key, name in data.excluded.items()
        if key in stored and stored[key]["결과구분"] != "등급제외"
    )
    if failures:
        raise ValueError("기존 병원 자료 대조 실패: " + ", ".join(failures))


def _insert_panel(cur, data):
    key = (공시차수코드, 자료판번호)
    cur.execute(
        "INSERT INTO 평가_공시차수 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (공시차수코드, 항목코드, "건강보험심사평가원", "17", 2, 1, 2022, START, END, GUIDE),
    )
    cur.execute(
        "INSERT INTO 평가_공시자료판 VALUES (%s,%s,%s,%s,%s)",
        (*key, data.checked_on, data.digest, "심평원 대장암 공개 상세 확인표"),
    )
    for code, metric in METRICS.items():
        name, area, direction, numerator, denominator, exclusions, kind, page, last_page, benchmark = metric
        cur.execute(
            "INSERT INTO 평가_공시지표정의 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (공시차수코드, code, 대상군코드, 1, name, area, "%", direction, numerator, denominator,
             exclusions, kind, REPORT + f"#page={page}", page, last_page),
        )
        cur.execute(
            "INSERT INTO 평가_공시판지표 VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (*key, code, 대상군코드, 1, benchmark, REPORT + "#page=10" if benchmark is not None else None),
        )
    hospitals = {row.병원키: row for row in data.observations}
    cur.executemany(
        "INSERT INTO 병원_공시평가 VALUES (%s,%s,%s,%s,%s,%s)",
        [(*key, r.병원키, "등급", r.등급, r.출처) for r in hospitals.values()],
    )
    cur.executemany(
        "INSERT INTO 병원_공시지표 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        [(*key, r.병원키, r.지표코드, 대상군코드, "공개", r.공시비율,
          r.분자건수, r.대상건수, r.예측상한) for r in data.observations],
    )


def _verify_panel(cur, data):
    cur.execute(
        "SELECT x.병원키, x.지표코드, x.공시상태, x.공시비율, x.분자건수, x.대상건수, "
        "x.예측재입원율상한, p.등급, p.기관원문URL, b.전체병원기준비율, d.정의출처URL, "
        "c.진료시작일, c.진료종료일 "
        "FROM 병원_공시지표 x JOIN 병원_공시평가 p USING (공시차수코드, 자료판번호, 병원키) "
        "JOIN 평가_공시판지표 b USING (공시차수코드, 자료판번호, 지표코드, 대상군코드) "
        "JOIN 평가_공시지표정의 d USING (공시차수코드, 지표코드, 대상군코드, 정의판) "
        "JOIN 평가_공시차수 c USING (공시차수코드) "
        "WHERE x.공시차수코드=%s AND x.자료판번호=%s",
        (공시차수코드, 자료판번호),
    )
    stored = cur.fetchall()
    expected = {
        (r.병원키, r.지표코드): (
            "공개", r.공시비율, r.분자건수, r.대상건수, r.예측상한, r.등급, r.출처,
            METRICS[r.지표코드][-1], REPORT + f"#page={METRICS[r.지표코드][-3]}", START, END,
        )
        for r in data.observations
    }
    actual = {
        (row["병원키"], row["지표코드"]): (
            row["공시상태"], row["공시비율"], row["분자건수"], row["대상건수"],
            row["예측재입원율상한"], row["등급"], row["기관원문URL"], row["전체병원기준비율"],
            row["정의출처URL"], row["진료시작일"], row["진료종료일"],
        )
        for row in stored
    }
    if len(stored) != len(expected) or actual != expected:
        raise ValueError("저장된 시범판의 기관 공시값·비교 기준·출처가 원본과 다릅니다")


def load_pilot(conn, path=DEFAULT_CSV):
    data = read_pilot(path)
    with conn.cursor() as cur:
        cur.execute("SELECT GET_LOCK(%s, 10) AS 잠금", (LOCK_NAME,))
        if cur.fetchone()["잠금"] != 1:
            raise ValueError("다른 대장암 시범 적재가 진행 중입니다")
        try:
            _verify_institutions(cur, data)
            run_sql_file(conn, SCHEMA)
            cur.execute(
                "SELECT 원본파일SHA256 FROM 평가_공시자료판 WHERE 공시차수코드=%s AND 자료판번호=%s",
                (공시차수코드, 자료판번호),
            )
            saved = cur.fetchone()
            if saved is None:
                _insert_panel(cur, data)
            elif saved["원본파일SHA256"] != data.digest:
                raise ValueError("같은 자료판 번호의 원본이 다릅니다. 저장한 시범판과 입력 파일을 대조해 주세요")
            _verify_panel(cur, data)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            if conn.open:
                cur.execute("SELECT RELEASE_LOCK(%s)", (LOCK_NAME,))
    return {
        "같은원본": saved is not None,
        "공개기관수": len({r.병원키 for r in data.observations}),
        "지표수": len(data.observations),
        "등급제외기관": sorted(data.excluded.values()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_CSV, help="검증된 대장암 공시 자료 확인표 CSV")
    args = parser.parse_args(argv)
    try:
        with closing(connect()) as conn:
            result = load_pilot(conn, args.file)
    except (ValueError, OSError, MySQLError) as exc:
        parser.exit(1, f"적재 실패 · {exc}\n")
    state = "기존 자료판 재대조" if result["같은원본"] else "시범 적재 완료"
    print(f"{state} · {result['공개기관수']}개 기관, {result['지표수']}개 공시값")
    if result["등급제외기관"]:
        print("등급제외 · 상세 미제공: " + ", ".join(result["등급제외기관"]))


if __name__ == "__main__":
    main()
