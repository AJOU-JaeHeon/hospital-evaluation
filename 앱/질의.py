"""화면이 부르는 질의 함수. SQL은 sql/질의/*.sql에 있고, 여기서는 불러서 값만 바꾼다."""
import json
import math
import re
import sys
from decimal import Decimal
from pathlib import Path
from statistics import median

import numpy as np
import pymysql

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import execute, load_sql, query  # noqa: E402
from 앱.문구 import UNKNOWN_CODE, UNKNOWN_MATCH  # noqa: E402
from 분석.품질점수 import MODEL_VERSION  # noqa: E402

__all__ = [
    "distance_km", "list_items", "list_sido", "list_sggu", "find_top_hospitals",
    "nearest_sggu", "find_top_hospitals_near",
    "near_big5_level", "scatter_points", "pareto_front", "hospital_detail",
    "region_stats", "list_users", "add_favorite", "remove_favorite", "list_favorites",
    "dashboard_summary", "sido_first_grade_counts", "type_distribution", "score_histogram",
    "hidden_hospitals", "model_pipeline_summary", "read_size_r2",
    "ltc_in_sggu", "ltc_hospitals_in_sggu", "ltc_supply", "ltc_supply_ranking",
    "add_ltc_favorite", "remove_ltc_favorite", "list_ltc_favorites",
    "ltc_supply_median", "ltc_unknown_note", "ltc_ranking_exclusions", "ltc_sido_supply", "ltc_detail",
]

DUPLICATE_KEY = 1062  # MySQL 중복 키 오류 번호
REGIONAL_CARE_ITEMS = ("01", "18", "19")  # 급성기뇌졸중, 폐렴, 중환자실


def _sql(name):
    return load_sql(f"질의/{name}.sql")


def _plain(value):
    """Decimal은 float로 바꾼다(화면과 그림이 쓰기 쉽게)."""
    return float(value) if isinstance(value, Decimal) else value


def _rows(rows):
    return [{k: _plain(v) for k, v in r.items()} for r in rows]


def distance_km(conn, lat1, lon1, lat2, lon2) -> float:
    row = query(conn, _sql("거리"), {"lat1": lat1, "lon1": lon1, "lat2": lat2, "lon2": lon2})[0]
    return float(row["거리_km"])


def list_items(conn) -> list:
    return _rows(query(conn, _sql("0_항목목록")))


def list_sido(conn) -> list:
    return _rows(query(conn, _sql("0_시도목록")))


def list_sggu(conn, 시도코드: str) -> list:
    return _rows(query(conn, _sql("0_시군구목록"), {"시도코드": 시도코드}))


def find_top_hospitals(conn, 항목코드: str, 시군구코드: str, 반경_km=None, limit: int = 20) -> list:
    params = {"항목코드": 항목코드, "시군구코드": 시군구코드, "limit": limit, "모델버전": MODEL_VERSION}
    if 반경_km is None:
        sql = _sql("1_1등급찾기")
    else:
        sql = _sql("1_반경내_1등급찾기")
        params["반경_km"] = float(반경_km)
    return _rows(query(conn, sql, params))


def _point(lat, lon):
    """좌표를 float 두 개로 바꾼다. 숫자가 아니거나 유한하지 않으면 ValueError(SQL에는 가지 않는다)."""
    lat, lon = float(lat), float(lon)
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError("좌표는 유한한 숫자여야 한다")
    # -180도와 +180도는 같은 자오선이다. MySQL 지리 경도 범위 (-180, 180]에 맞춘다.
    return lat, 180.0 if lon == -180.0 else lon


def nearest_sggu(conn, lat: float, lon: float):
    """(위도, 경도)에서 가장 가까운 병원이 속한 시군구. 병원이 없으면 None. 좌표는 바인딩 값이다."""
    lat, lon = _point(lat, lon)
    rows = _rows(query(conn, _sql("9_가까운시군구"), {"lat": lat, "lon": lon}))
    return rows[0] if rows else None


def find_top_hospitals_near(conn, 항목코드: str, lat: float, lon: float, 반경_km=None, limit: int = 20) -> list:
    """find_top_hospitals와 같은 행. 거리는 시군구 대표 위치가 아니라 (위도, 경도)에서 잰다."""
    lat, lon = _point(lat, lon)
    params = {"항목코드": 항목코드, "lat": lat, "lon": lon, "limit": limit, "모델버전": MODEL_VERSION}
    if 반경_km is None:
        sql = _sql("9_가까운1등급")
    else:
        sql = _sql("9_가까운1등급_반경내")
        params["반경_km"] = float(반경_km)
    return _rows(query(conn, sql, params))


def web_hospital_candidates(conn, item, scope, radius, *, district=None, point=None) -> list:
    """공식 평가와 모델 근거를 포함한 웹 검색 후보 20곳."""
    lat, lon = _point(*point) if point is not None else (None, None)
    return _rows(query(conn, _sql("웹_병원후보"), {
        "항목코드": item, "등급범위": scope, "반경_km": radius, "시군구코드": district,
        "lat": lat, "lon": lon, "모델버전": MODEL_VERSION,
    }))


HIRA_EVALUATIONS = "https://www.hira.or.kr/ra/eval/getDiagEvlList.do"
# 아래 링크는 항목의 공식 기준이다. 병원_평가에는 기관 등급을 그 차수와 연결하는 열이 없다.
MATCH_EVIDENCE = {
    "15": ("암 치료를 하고 요양급여 비용을 청구한 기관",
           "https://www.hira.or.kr/cms/open/04/04/12/2024_9.pdf#page=4"),
    "18": ("지역사회획득 폐렴 입원이 일정 건수 이상인 병원급 이상 기관",
           "https://www.hira.or.kr/cms/open/04/04/12/2025_7.pdf#page=6"),
    "19": ("중환자실 입원 진료를 평가한 종합병원급 기관",
           "https://www.hira.or.kr/bbsDummy.do?brdBltNo=11228&brdScnBltNo=4&pgmid=HIRAA020041000100"),
    "21": ("공식 기준에 맞는 마취료를 일정 건수 이상 청구한 기관",
           "https://www.hira.or.kr/bbsDummy.do?brdBltNo=11469&brdScnBltNo=4&pgmid=HIRAA020002000100"),
    "24": ("외래에서 혈압·혈당강하제를 원외처방한 의원",
           "https://www.hira.or.kr/cms/open/04/04/12/2025_1.pdf#page=10"),
}


def _match_state(code, kind, grade, hospital_type):
    if kind is None:
        # 이 수집판의 통합 평가와 심평원 공시 모두 의원 대상이다. 다른 항목의 누락은 미확인으로 둔다.
        return "평가 대상 다름" if code == "24" and hospital_type != "31" else "자료 미확인"
    if kind == "등급제외":
        return kind
    if (kind == "등급" and grade == 1) or (code == "16" and kind == "양호"):
        return "조건 충족"
    return "다른 등급"


def web_hospital_matches(conn, codes, radius, *, district=None, point=None):
    """공식 평가 이름·기준과 병원별 복합 검색 결과. 등록되지 않은 코드는 받지 않는다."""
    names = {row["항목코드"]: row["항목명"] for row in list_items(conn)}
    if any(code not in names for code in codes):
        raise ValueError("등록된 평가항목을 골라 주세요")
    criteria = []
    for code in codes:
        scope, source = MATCH_EVIDENCE.get(code, (None, HIRA_EVALUATIONS))
        criteria.append({"항목코드": code, "항목명": names[code], "대상안내": scope, "출처": source})

    lat, lon = _point(*point) if point is not None else (None, None)
    rows = _rows(query(conn, _sql("웹_복합평가"), {
        "선택항목": json.dumps(codes), "항목수": len(codes), "반경_km": radius,
        "시군구코드": district, "lat": lat, "lon": lon,
    }))
    candidates = {}
    for row in rows:
        code, kind, grade = (row.pop(key) for key in ("항목코드", "결과구분", "등급"))
        row["충족수"] = int(row["충족수"])
        row["선택지역"] = bool(row["선택지역"])
        hospital_type = row.pop("종별코드")
        candidate = candidates.setdefault(row["병원키"], {**row, "평가": {}})
        candidate["평가"][code] = {"상태": _match_state(code, kind, grade, hospital_type),
                                "결과구분": kind, "등급": grade, "평가기간": None}
    return {"평가항목": criteria, "후보": list(candidates.values())}


def near_big5_level(conn, 시군구코드: str, limit: int = 20) -> list:
    rows = _rows(query(conn, _sql("2_빅5급_가까운"),
                       {"시군구코드": 시군구코드, "limit": limit, "모델버전": MODEL_VERSION}))
    for r in rows:
        # 절약 거리는 저장하지 않고 조회할 때 계산한다. 음수는 0으로 둔다.
        r["절약_km"] = max(0.0, r["빅5까지_km"] - r["거리_km"])
    return rows


def scatter_points(conn, 시군구코드: str, max_km: float = 300) -> list:
    return _rows(query(conn, _sql("2_산점도"),
                       {"시군구코드": 시군구코드, "max_km": float(max_km), "모델버전": MODEL_VERSION}))


def pareto_front(points: list) -> list:
    """(거리, 품질) 점마다 경계선 위이면 True. 거리가 같거나 짧고 품질이 같거나 높으며 하나라도 엄격하게 나은 다른 점이 있으면 False."""
    result = []
    for i, (d, q) in enumerate(points):
        dominated = any(
            j != i and dj <= d and qj >= q and (dj < d or qj > q)
            for j, (dj, qj) in enumerate(points))
        result.append(not dominated)
    return result


def hospital_basic(conn, 병원키: str):
    rows = _rows(query(conn, _sql("3_기본"), {"병원키": 병원키}))
    return rows[0] if rows else None


def hospital_detail(conn, 병원키: str) -> dict:
    p = {"병원키": 병원키}
    pq = {"병원키": 병원키, "모델버전": MODEL_VERSION}
    base = hospital_basic(conn, 병원키)
    quality = _rows(query(conn, _sql("3_품질"), pq))
    quality = quality[0] if quality else None
    if quality is not None:
        quality["숨은우수여부"] = bool(quality["숨은우수여부"])
        contrib = _rows(query(conn, _sql("3_기여항목"), pq))  # SQL이 기여 내림차순으로 낸다
    else:
        contrib = []
    return {
        "기본": base,
        "평가": _rows(query(conn, _sql("3_평가"), p)),
        "진료과목": _rows(query(conn, _sql("3_진료과목"), p)),
        "장비": _rows(query(conn, _sql("3_장비"), p)),
        "간호등급": _rows(query(conn, _sql("3_간호등급"), p)),
        "품질": quality,
        "기여항목": contrib,
        "참고자원": _rows(query(conn, _sql("3_병원참고자원"), p)) if base else [],
    }


def local_stroke_resources(conn, district):
    rows = _rows(query(conn, _sql("웹_지역뇌졸중자원"), {"시군구코드": district}))
    by_hospital = {}
    for row in rows:
        hospital = by_hospital.setdefault(row["병원키"], {
            **{name: row[name] for name in ("병원키", "병원명", "종별명", "결과구분", "등급")}, "자원": [],
        })
        if row["이름"] is not None:
            hospital["자원"].append({name: row[name] for name in ("종류", "이름", "근거", "수")})
    return {"병원수": rows[0]["전체시설수"] if rows else 0, "병원": list(by_hospital.values())}


def region_stats(conn, 항목코드: str) -> dict:
    p = {"항목코드": 항목코드}
    return {
        "서울비율": _rows(query(conn, _sql("4_서울비율"), p)),
        "인구대비": _rows(query(conn, _sql("4_인구대비"), p)),
        "사각지대": _rows(query(conn, _sql("4_사각지대"), {"항목코드": 항목코드, "모델버전": MODEL_VERSION})),
    }


def add_favorite(conn, 사용자번호: int, 병원키: str, 메모) -> bool:
    """한 트랜잭션으로 등록한다. 이미 등록했으면 되돌리고 False."""
    params = {"사용자번호": 사용자번호, "병원키": 병원키, "메모": 메모}
    conn.begin()
    try:
        with conn.cursor() as cur:
            cur.execute(_sql("5_등록"), params)
        conn.commit()
        return True
    except pymysql.err.IntegrityError as e:
        conn.rollback()
        if e.args and e.args[0] == DUPLICATE_KEY:
            return False
        raise
    except Exception:
        conn.rollback()
        raise


def update_favorite_memo(conn, 사용자번호: int, 병원키: str, 메모):
    execute(conn, _sql("5_메모수정"), {"사용자번호": 사용자번호, "병원키": 병원키, "메모": 메모})


def remove_favorite(conn, 사용자번호: int, 병원키: str) -> int:
    """한 트랜잭션으로 지운다. 지운 행 수를 돌려준다."""
    conn.begin()
    try:
        with conn.cursor() as cur:
            cur.execute(_sql("5_삭제"), {"사용자번호": 사용자번호, "병원키": 병원키})
            n = cur.rowcount
        conn.commit()
        return n
    except Exception:
        conn.rollback()
        raise


def list_favorites(conn, 사용자번호: int) -> list:
    return _rows(query(conn, _sql("5_목록"), {"사용자번호": 사용자번호}))


def list_users(conn) -> list:
    return _rows(query(conn, _sql("5_사용자")))


def dashboard_summary(conn) -> dict:
    """홈 화면의 요약 카드와 데이터 현황. 숫자는 모두 DB에서 센다."""
    r = _rows(query(conn, _sql("6_현황요약"), {"모델버전": MODEL_VERSION}))[0]
    lo, hi = r.pop("질병통계_최소연도"), r.pop("질병통계_최대연도")
    r["질병통계_연도범위"] = None if lo is None else (int(lo), int(hi))
    r["모델버전"] = MODEL_VERSION
    return r


def sido_first_grade_counts(conn, 항목코드: str) -> list:
    return _rows(query(conn, _sql("6_시도별_1등급"), {"항목코드": 항목코드}))


def type_distribution(conn) -> list:
    return _rows(query(conn, _sql("6_종별분포")))


def score_histogram(conn, bins: int = 20) -> dict:
    """저장된 축소점수를 그대로 구간으로 센다(변환·순위화 없음). 빅5 점수는 따로 돌려준다."""
    rows = _rows(query(conn, _sql("6_점수분포"), {"모델버전": MODEL_VERSION}))
    big5 = [{"병원명": r["병원명"], "축소점수": r["축소점수"]} for r in rows if r["빅5"]]
    if not rows:
        return {"구간경계": [], "병원수": [], "빅5점수": big5}
    counts, edges = np.histogram([r["축소점수"] for r in rows], bins=bins)
    return {"구간경계": [float(e) for e in edges], "병원수": [int(c) for c in counts], "빅5점수": big5}


def hidden_hospitals(conn, limit: int | None = 10) -> list:
    rows = query(conn, _sql("6_숨은우수목록"), {"모델버전": MODEL_VERSION})
    return _rows(rows[:limit])


def hidden_hospital_evidence(conn, item, sido=None):
    """공식 상위 평가에서 규모 모델 후보의 교집합과 같은 지역의 대안을 읽는다."""
    assessment = next((row for row in list_items(conn) if row["항목코드"] == item), None)
    if assessment is None:
        raise ValueError("등록된 평가항목을 골라 주세요")
    if sido is not None and not any(row["시도코드"] == sido for row in list_sido(conn)):
        raise ValueError("등록된 시도를 골라 주세요")
    scope, source = MATCH_EVIDENCE.get(item, (None, HIRA_EVALUATIONS))
    rows = _rows(query(conn, _sql("웹_숨은우수_평가근거"), {
        "항목코드": item, "시도코드": sido, "모델버전": MODEL_VERSION,
    }))
    overall = rows[0] if rows else {}
    hidden, alternatives = [], []
    for row in rows:
        listing = {key: row[key] for key in (
            "병원키", "병원명", "시도명", "시군구명", "종별명", "결과구분", "등급",
        )}
        if row["숨은우수여부"]:
            hidden.append(listing | {key: row[key] for key in (
                "축소점수", "규모예측점수", "잔차", "평가항목수",
            )})
        else:
            alternatives.append(listing)
    return {
        "평가항목": assessment | {"대상안내": scope, "출처": source},
        "공식상위수": int(overall.get("공식상위수", 0)),
        "규모예측수": int(overall.get("규모예측수", 0)),
        "숨은후보": hidden,
        "공식평가대안": alternatives,
    }


def model_pipeline_summary(conn) -> dict:
    """홈의 모델 흐름(원본 등급표 -> 행렬분해 -> 숨은 우수)에 쓰는 숫자. 모두 DB에서 센다."""
    return _rows(query(conn, _sql("6_모델흐름"), {"모델버전": MODEL_VERSION}))[0]


def read_size_r2(path: Path = ROOT / "결과" / "규모분석.md"):
    """결과/규모분석.md의 `| 랜덤 포레스트 | 0.7060 |` 행 값. 파일이나 행이 없으면 None(지어내지 않는다)."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"^\|\s*랜덤 포레스트\s*\|\s*(-?\d+(?:\.\d+)?)\s*\|", text, re.M)
    return float(m.group(1)) if m else None


# ===== 장기요양(요양원) 질의. 요양원 등급(A~E)과 요양병원 등급(1~5)은 다른 잣대라 함수도 따로 둔다. =====

def _bools(rows, *names):
    """뷰의 0/1 열을 bool로 바꾼다(NULL은 그대로)."""
    for r in rows:
        for n in names:
            if r.get(n) is not None:
                r[n] = bool(r[n])
    return rows


def ltc_in_sggu(conn, 시군구코드: str) -> list:
    """시군구의 입소시설(요양원). 등급 A→E, 평가 없음 맨 아래, 평가연도 최근 먼저, 정원 큰 순."""
    return _bools(_rows(query(conn, _sql("8_요양원목록"), {"시군구코드": 시군구코드})), "이전주기")


def ltc_hospitals_in_sggu(conn, 시군구코드: str) -> list:
    """시군구의 요양병원(종별 28)과 적정성평가(항목 10) 등급. 등급 1→5."""
    return _rows(query(conn, _sql("8_요양병원목록"), {"시군구코드": 시군구코드}))


def ltc_detail(conn, 기관코드: str):
    """요양원 한 곳의 근거 값(설명용). 입소시설이 아니거나 없으면 None."""
    rows = _bools(_rows(query(conn, _sql("8_요양원상세"), {"기관코드": 기관코드})), "이전주기")
    return rows[0] if rows else None


def ltc_compare_evidence(conn, first: str, second: str) -> dict:
    """최신 정기평가 원값과 전국의 같은 시설 유형·정원 구간 인력 중앙값."""
    params = {"first": first, "second": second}
    areas = _rows(query(conn, _sql("8_요양원영역"), params))
    peers = _rows(query(conn, _sql("8_요양원인력비교군"), params))
    result = {code: {"평가": None, "인력기준": None} for code in (first, second)}
    for area in areas:
        evidence = result[area["기관코드"]]
        if evidence["평가"] is None:
            evidence["평가"] = {key: area[key] for key in ("평가연도", "급여종류", "총점")}
            evidence["평가"]["영역"] = []
        if area["점수"] is not None:
            evidence["평가"]["영역"].append({"영역명": area["영역명"], "점수": area["점수"]})
    for peer in peers:
        code = peer["기관코드"]
        if code not in result:
            continue
        cohort = [row for row in peers
                  if (row["유형"], row["정원구간"]) == (peer["유형"], peer["정원구간"])]
        reference = {"정원구간": peer["정원구간"]}
        for key in ("요양보호사당정원", "간호인력당정원"):
            known = [row[key] for row in cohort if row[key] is not None]
            reference[key] = {"중앙값": median(known) if known else None, "기관수": len(known)}
        result[code]["인력기준"] = reference
    return result


def ltc_supply(conn, 시군구코드: str):
    """시군구의 요양 공급 지표 한 행. 없는 시군구면 None."""
    rows = _bools(_rows(query(conn, _sql("8_시군구공급"), {"시군구코드": 시군구코드})), "대응누락", "행정코드없음")
    return rows[0] if rows else None


def ltc_unknown_note(supply):
    """입소시설이 0인 이유가 시군구를 연결하지 못한 것이면 그 안내 문구, 아니면 None.
    이 경우에는 '요양원이 없다'고 말하지 않는다. 화면 8과 웹 API가 같이 쓴다."""
    if supply is None or supply["입소시설수"] != 0:
        return None
    return UNKNOWN_MATCH if supply["대응누락"] else UNKNOWN_CODE if supply["행정코드없음"] else None


def ltc_supply_ranking(conn, n: int = 20) -> list:
    """고령 인구 1천 명당 입소 정원이 낮은 순. 대응 누락 시도와 고령 인구가 NULL인 시군구는 뺀다."""
    return _rows(query(conn, _sql("8_공급순위"), {"n": int(n)}))


def ltc_supply_median(conn):
    """고령 1천 명당 입소 정원의 시군구 중앙값. 순위와 같은 기준(요양원이 있고 시군구 확인 누락이 없는 시도, 고령 인구 있음).
    대상이 없으면 None. 대상 시군구 수도 함께 돌려준다: (중앙값, 시군구 수)."""
    vals = sorted(float(r["고령천명당정원"]) for r in query(conn, _sql("8_공급값목록")))
    if not vals:
        return None, 0
    mid = len(vals) // 2
    med = vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2
    return med, len(vals)


def web_regional_care(conn, item):
    """같은 시군구에서 공개 1등급 병원 거리와 고령 인구 대비 요양원 정원을 비교한다."""
    if item not in REGIONAL_CARE_ITEMS:
        raise ValueError("급성기 평가항목을 골라 주세요")
    rows = _rows(query(conn, _sql("웹_지역돌봄"), {"항목코드": item}))
    distances = [row["거리_km"] for row in rows if not row["행정코드없음"] and row["거리_km"] is not None]
    mid_distance = median(distances) if distances else None
    mid_capacity, capacity_count = ltc_supply_median(conn)
    for row in rows:
        no_region_code = row.pop("행정코드없음")
        partial_supply = row.pop("대응누락")
        missing_point = row.pop("대표지점없음")
        distance = row["거리_km"]
        row["거리안내"] = None
        if distance is None:
            row["거리안내"] = "대표 지점 미확인" if missing_point else "거리를 계산할 수 있는 1등급 병원 없음"

        row["정원안내"] = None
        if no_region_code or partial_supply:
            row["입소정원"] = row["고령천명당정원"] = None
            row["정원안내"] = "시군구 연결 미확인" if no_region_code else "이 시도에 시군구를 확인하지 못한 요양원이 있음"
        elif row["고령천명당정원"] is None:
            row["정원안내"] = "고령 인구 자료 미확인"

        rate = row["고령천명당정원"]
        row["비교구간"] = "unknown"
        if None not in (distance, rate, mid_distance, mid_capacity):
            access = "near" if distance <= mid_distance else "far"
            supply = "high" if rate >= mid_capacity else "low"
            row["비교구간"] = access + "-" + supply

    return {
        "항목코드": item,
        "거리기준": {"값": mid_distance, "시군구수": len(distances)},
        "정원기준": {"값": mid_capacity, "시군구수": capacity_count},
        "지역": rows,
    }


def ltc_ranking_exclusions(conn) -> dict:
    """공급 순위에서 뺀 시군구 수: {'요양원없음': n, '대응누락': m}."""
    r = _rows(query(conn, _sql("8_순위제외수")))[0]
    return {k: int(v) for k, v in r.items()}


def ltc_sido_supply(conn) -> list:
    """모든 시도의 고령 1천 명당 입소 정원(낮은 순)과 제외 이유 열(대응누락수, 고령없음수).
    둘 중 하나라도 0보다 큰 시도는 합이 모자라므로 막대에 쓰지 않는다. 이유는 화면이 적는다."""
    rows = _rows(query(conn, _sql("8_시도공급")))
    for r in rows:
        r["대응누락수"], r["고령없음수"] = int(r["대응누락수"]), int(r["고령없음수"])
    return rows


def add_ltc_favorite(conn, 사용자번호: int, 기관코드: str, 메모) -> bool:
    """add_favorite와 같은 규칙: 한 트랜잭션, 이미 등록했으면 되돌리고 False."""
    params = {"사용자번호": 사용자번호, "기관코드": 기관코드, "메모": 메모}
    conn.begin()
    try:
        with conn.cursor() as cur:
            cur.execute(_sql("5_요양등록"), params)
        conn.commit()
        return True
    except pymysql.err.IntegrityError as e:
        conn.rollback()
        if e.args and e.args[0] == DUPLICATE_KEY:
            return False
        raise
    except Exception:
        conn.rollback()
        raise


def remove_ltc_favorite(conn, 사용자번호: int, 기관코드: str) -> int:
    """한 트랜잭션으로 지운다. 지운 행 수를 돌려준다."""
    conn.begin()
    try:
        with conn.cursor() as cur:
            cur.execute(_sql("5_요양삭제"), {"사용자번호": 사용자번호, "기관코드": 기관코드})
            cnt = cur.rowcount
        conn.commit()
        return cnt
    except Exception:
        conn.rollback()
        raise


def list_ltc_favorites(conn, 사용자번호: int) -> list:
    return _rows(query(conn, _sql("5_요양목록"), {"사용자번호": 사용자번호}))
