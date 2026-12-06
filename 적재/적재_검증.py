"""적재한 행 수를 원본 행 수와 맞춰 보고 결과/적재검증.md에 쓴다. 원본 ≠ 적재 + 제외면 AssertionError."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, query  # noqa: E402
from 적재.적재_실행 import (HIRA_FILES, RESULT_DIR, build_child_rows, build_disease_rows,  # noqa: E402
                            build_eval_rows, build_hospital_rows, build_sggu_rows, read_disease_csv,
                            read_eval_json, read_hira_csv)
from 적재.정제 import assign_sido, unify_sggu_code  # noqa: E402

BIG5 = ["서울대학교병원", "삼성서울병원", "재단법인아산사회복지재단 서울아산병원",
        "연세대학교의과대학세브란스병원", "학교법인가톨릭학원가톨릭대학교서울성모병원"]


def _count(conn, table):
    return query(conn, f"SELECT COUNT(*) AS n FROM `{table}`")[0]["n"]


def collect(conn):
    """(테이블, 원본 행 수, 적재 행 수, {사유: 건수}, 설명) 목록을 만든다."""
    hosp = read_hira_csv(HIRA_FILES["병원"])
    fac = read_hira_csv(HIRA_FILES["시설"])
    dept = read_hira_csv(HIRA_FILES["진료과목"])
    equip = read_hira_csv(HIRA_FILES["장비"])
    nurse = read_hira_csv(HIRA_FILES["간호등급"])
    disease = read_disease_csv()
    records = read_eval_json()

    h_rows, h_ex = build_hospital_rows(hosp, fac)
    keys = {r[0] for r in h_rows}
    out = []
    sido_src = {assign_sido(s, unify_sggu_code(c)) for s, c in zip(hosp["시도코드"], hosp["시군구코드"])}
    out.append(("시도", len(sido_src), _count(conn, "시도"), {}, "원본 = 병원정보 CSV의 서로 다른 시도(광주 가르기 뒤)"))
    out.append(("종별", hosp["종별코드"].nunique(), _count(conn, "종별"), {}, "원본 = 병원정보 CSV의 서로 다른 종별코드"))
    sggu_src = len(build_sggu_rows(hosp))
    out.append(("시군구", sggu_src, _count(conn, "시군구"), {}, "원본 = 병원정보 CSV의 서로 다른 시군구코드(옛 광주 코드 통일 뒤)"))
    out.append(("병원", len(hosp), _count(conn, "병원"), dict(h_ex), "원본 = 병원정보 CSV 행"))
    out.append(("진료과목", dept["진료과목코드"].nunique(), _count(conn, "진료과목"), {}, "원본 = 진료과목정보 CSV의 서로 다른 코드"))
    out.append(("장비", equip["장비코드"].nunique(), _count(conn, "장비"), {}, "원본 = 의료장비정보 CSV의 서로 다른 코드"))
    out.append(("간호등급유형", nurse["유형코드"].nunique(), _count(conn, "간호등급유형"), {}, "원본 = 간호등급정보 CSV의 서로 다른 유형코드"))
    for kind, df, tbl in (("진료과목", dept, "병원_진료과목"), ("장비", equip, "병원_장비"), ("간호등급", nurse, "병원_간호등급")):
        _, ex = build_child_rows(df, keys, kind)
        out.append((tbl, len(df), _count(conn, tbl), dict(ex), "원본 = 해당 CSV 행"))
    cells = sum(1 for r in records for c in r if c.startswith("asmGrd"))
    _, ex = build_eval_rows(records, keys)
    out.append(("병원_평가", cells, _count(conn, "병원_평가"), dict(ex), f"원본 = 평가 JSON {len(records):,}건의 asmGrdNN 칸"))
    sido_rows, nat_rows = build_disease_rows(disease)
    out.append(("질병통계", len(sido_rows), _count(conn, "질병통계"), {}, "원본 = 질병통계 CSV 중 시도별 행('계' 제외)"))
    out.append(("질병통계_전국", len(nat_rows), _count(conn, "질병통계_전국"), {}, "원본 = 질병통계 CSV 중 '계' 행"))
    big5_src = int(hosp["요양기관명"].isin(BIG5).sum())
    out.append(("비교기준병원", len(BIG5), _count(conn, "비교기준병원"), {}, f"원본 = 사용자가 확정한 빅5 이름 5개(원본 CSV에서 이름이 같은 행 {big5_src}건)"))
    return out


def run_checks(conn, path) -> list:
    """정규화 검증 SQL(05_정규화검증.sql)의 SELECT를 하나씩 돌려 [{검사, 위반수}]를 돌려준다.

    문장 분리는 db.run_sql_file과 같다: -- 줄을 빼고 줄 끝 ;로 나눈다.
    """
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    text = "\n".join(l for l in lines if not l.strip().startswith("--"))
    stmts, buf = [], []
    for line in text.split("\n"):
        buf.append(line)
        if line.rstrip().endswith(";"):
            stmts.append("\n".join(buf).strip().rstrip(";").strip())
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        stmts.append(tail)
    results = []
    for s in stmts:
        if not s.upper().startswith("SELECT"):
            continue
        r = query(conn, s)[0]
        results.append({"검사": r["검사"], "위반수": int(r["위반수"])})
        print(f"{r['위반수']:>8,}  {r['검사']}")
    return results


def write_report(lines: list, path: Path) -> None:
    """표 부분을 새로 쓰되, 기존 파일의 `## ` 절(인구 결합, 장기요양)은 그대로 남긴다."""
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    k = old.find("\n## ")
    kept = old[k:].rstrip("\n") + "\n" if k >= 0 else ""
    path.write_text("\n".join(lines) + "\n" + kept, encoding="utf-8")


def source_exception_lines(conn):
    """원본끼리 다르게 잡힌 키와 적용한 지역 조정의 근거를 낸다."""
    hospitals = read_hira_csv(HIRA_FILES["병원"])
    known = set(hospitals["암호화요양기호"])
    lines = ["### 원본 기관과 시군구 대응의 차이", "",
             "| 자료 | 병원 기준 원본에 없는 기관 |", "|---|---:|"]
    for title in ("시설", "진료과목", "장비", "간호등급"):
        raw = read_hira_csv(HIRA_FILES[title])
        unmatched = raw.loc[~raw["암호화요양기호"].isin(known)]
        group = unmatched.groupby("종별코드명")["암호화요양기호"].nunique() if "종별코드명" in unmatched else {}
        why = ", ".join(f"{name} {count:,}곳" for name, count in group.items())
        lines.append(f"| {title} | {unmatched['암호화요양기호'].nunique():,}곳 {('(' + why + ')') if why else ''} |")
    evaluations = {row["ykiho"]: row for row in read_eval_json() if row["ykiho"] not in known}
    lines += [f"| 병원평가 | {len(evaluations):,}곳 |", "", "병원평가에만 있는 기관입니다.", "",
              "| 원본 기관명 | 원본 소재지(시도·시군구) |", "|---|---|"]
    for row in sorted(evaluations.values(), key=lambda row: row.get("yadmNm") or ""):
        place = " ".join((row.get("addr") or "").split()[:2])
        lines.append(f"| {row.get('yadmNm') or '미확인'} | {place or '미확인'} |")
    original_codes = sorted(set(zip(hospitals["시도코드"], hospitals["시군구코드"])))
    adjusted = [(sido, code, assign_sido(sido, unify_sggu_code(code)), unify_sggu_code(code))
                for sido, code in original_codes]
    lines += ["", "병원 원본의 행정구역 표기를 정리한 코드 조합입니다.", "",
              "| 원본 시도 / 시군구 | 적재 시도 / 시군구 |", "|---|---|"]
    lines.extend(f"| {sido} / {code} | {new_sido} / {new_code} |"
                 for sido, code, new_sido, new_code in adjusted if (sido, code) != (new_sido, new_code))
    unmatched_regions = query(conn, """SELECT 시군구코드, 시군구명 FROM 시군구
                                       WHERE 행정기관코드 IS NULL ORDER BY 시군구코드""")
    lines += ["", "행정안전부 코드 미연결 지역은 " + (
        ", ".join(f"{row['시군구명']}({row['시군구코드']})" for row in unmatched_regions) or "없음") + "입니다.", ""]
    return lines


def main() -> None:
    conn = connect()
    try:
        rows = collect(conn)
        exceptions = source_exception_lines(conn)
    finally:
        conn.close()
    t = RESULT_DIR / "_적재시간.json"
    elapsed = json.loads(t.read_text(encoding="utf-8"))["elapsed_sec"] if t.exists() else None
    lines = ["# 적재 검증", "",
             "원본 행 수 = 적재 행 수 + 제외 행 수가 모든 표에서 맞는다(맞지 않으면 이 스크립트가 AssertionError를 낸다).", ""]
    if elapsed is not None:
        lines += [f"적재에 걸린 시간(원본 읽기부터 06·07 SQL까지): {elapsed:,.1f}초", ""]
    lines += ["| 테이블 | 원본 행 수 | 적재 행 수 | 제외 행 수 | 제외 사유 | 원본 정의 |", "|---|---:|---:|---:|---|---|"]
    bad = []
    for tbl, src, loaded, ex, note in rows:
        excl = sum(ex.values())
        why = ", ".join(f"{k} {v:,}" for k, v in ex.items()) or "-"
        lines.append(f"| {tbl} | {src:,} | {loaded:,} | {excl:,} | {why} | {note} |")
        if src != loaded + excl:
            bad.append(f"{tbl}: 원본 {src} != 적재 {loaded} + 제외 {excl}")
    RESULT_DIR.mkdir(exist_ok=True)
    write_report(lines + [""] + exceptions, RESULT_DIR / "적재검증.md")
    assert not bad, "; ".join(bad)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
