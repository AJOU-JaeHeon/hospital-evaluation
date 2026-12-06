"""자연어 질문 → SQL → 검사 → 읽기 전용 실행. LLM 호출은 앱/llm.py의 ask_json 하나다."""
import math
import re
import time

import pymysql

from db import LLM_VIEWS, query
from 앱 import 질의
from 앱.llm import ask_json
from 앱.sql_검사 import check_llm_sql, limit_rows

MAX_ROWS = 100
EXPLAIN_NO_PRIV = 1345  # EXPLAIN/SHOW can not be issued; lacking privileges for underlying table
EXPLAIN_NOTE = "읽기 전용 계정은 뷰 밑 테이블 권한이 없어 실행 계획을 볼 수 없습니다"
# 화면 7의 예시 질문 버튼과 시연 시나리오 6이 같은 문장을 쓴다
EXAMPLES = ["서울에서 천식 1등급인 병원을 보여 줘",
            "품질 점수가 가장 높은 병원 5곳은?",
            "시도별로 폐렴 1등급 병원 수를 알려 줘"]

SQL_SCHEMA = {
    "type": "object",
    "required": ["sql", "설명"],
    "properties": {"sql": {"type": "string"}, "설명": {"type": "string"}},
}

_SEARCH_FIELDS = ("item", "sido", "sggu", "origin", "scope", "sort", "radius")
_WEB_SCHEMA = {
    **SQL_SCHEMA,
    "properties": {
        **SQL_SCHEMA["properties"],
        "search": {
            "type": "object",
            "required": list(_SEARCH_FIELDS),
            "properties": {name: {"type": "string"} for name in _SEARCH_FIELDS},
        },
    },
}

_SEARCH_RULES = """
웹앱에서는 먼저 질문 유형을 판단한다. 질환·평가항목으로 주변 병원 후보를 찾는 질문에만 아래 search 형식을 우선 사용한다.
이때 sql을 빈 문자열로 하고 search를 넣는다.
search의 키는 item, sido, sggu, origin, scope, sort, radius다. 값은 모두 문자열이다.
- item은 아래 목록의 실제 코드다. 평가항목을 말하지 않았거나 목록에 없으면 빈 문자열을 쓴다.
- sido는 시도 이름, sggu는 시군구 이름이다(예: 대구와 북구). 도·광역시만 말하면 시군구는 비운다. 없는 지역을 가정하지 않는다.
- origin은 자기 위치 기준이면 loc, 그 외에는 region이다. 좌표나 상세 주소는 출력하지 않는다.
- scope는 평가 1등급(천식 양호 포함)만이면 top, 등급을 함께 비교하거나 평가 우선이면 all이다. 별도 조건이 없으면 top을 쓴다.
- sort는 평가 결과를 우선하면 grade, 그 외에는 distance다. radius는 질문에 나온 반경을 km 숫자로 쓰고 없으면 비운다.
- 집계·통계, 기관명 지정, 특정 등급(2~5)만 찾기, 요양원 검색, 모델 점수순 검색, 특정 행정구역 안의 목록 조회는 기존 SQL 형식을 사용하고 search를 생략한다.
- 대장암 세부 공시 수치(림프절 검사율, 보조항암치료 이행률, 30일 재입원율)는 앱이 공식 자료판에서 조회한다. 주변 후보를 물으면 대장암 search로 연결한다. 세부 지표를 묻고 등급 조건이 없으면 scope는 all이다. 기관명이나 행정구역을 지정하면 SQL로 해당 기관의 v_llm_병원.병원키와 병원명을 원래 열 이름으로 반환한다. 세부 지표를 SQL로 계산하거나 다른 등급을 대신 반환하지 않는다.
예시 질문: 대구 북구 근처에서 위암 평가가 좋은 병원을 찾고 싶어
위암이 아래 항목 목록에 있다면 답: {"sql":"","설명":"","search":{"item":"13","sido":"대구","sggu":"북구","origin":"region","scope":"top","sort":"distance","radius":""}}
평가항목 목록:
"""


def _region_key(value):
    return re.sub(r"[^가-힣]", "", value)


def _sido_key(value):
    return re.sub(r"(특별자치도|특별자치시|특별시|광역시|도)$", "", _region_key(value))


def _validated_search(conn, proposed, items):
    item = next((row for row in items if row["항목코드"] == proposed.get("item")), {})
    sido = {}
    sggu = {}
    if proposed.get("origin") != "loc" and proposed.get("sido"):
        name = _sido_key(proposed["sido"])
        sido = next((row for row in 질의.list_sido(conn) if _sido_key(row["시도명"]) == name), {})
        if sido and proposed.get("sggu"):
            name = _region_key(proposed["sggu"])
            rows = 질의.list_sggu(conn, sido["시도코드"])
            exact = [row for row in rows if name and _region_key(row["시군구명"]) == name]
            matches = exact or [
                row for row in rows if len(name) >= 2 and _region_key(row["시군구명"]).endswith(name)
            ]
            if len(matches) == 1:
                sggu = matches[0]
    try:
        radius = float(proposed.get("radius", ""))
    except (ValueError, TypeError):
        radius = None
    return {
        "item": item.get("항목코드", ""), "itemName": item.get("항목명", ""),
        "sido": sido.get("시도코드", ""), "sidoName": sido.get("시도명", ""),
        "sggu": sggu.get("시군구코드", ""), "sgguName": sggu.get("시군구명", ""),
        "origin": "loc" if proposed.get("origin") == "loc" else "region",
        "scope": "all" if proposed.get("scope") == "all" else "top",
        "sort": "grade" if proposed.get("sort") == "grade" else "distance",
        "radius": radius if radius is not None and math.isfinite(radius) and radius > 0 else None,
    }

_RULES = """너는 MySQL 8 SQL 작성 도우미다. 사용자의 한국어 질문을 SELECT 문 하나로 바꾸고, 답은 json 한 개로만 낸다.

규칙:
- 아래 뷰만 쓴다. 다른 표, information_schema, 주석, 세미콜론, 쉼표 조인은 쓰지 않는다. 조회(SELECT, WITH)만 쓴다.
- 1등급: v_llm_병원등급.일등급여부 = 1 이다. 평가 결과가 '등급'이고 등급이 1이거나, 항목코드 16(천식)에서 결과구분이 '양호'인 경우다.
- 천식 평가는 등급이 아니라 '양호' 여부로 나온다. 천식 양호는 1등급으로 센다(일등급여부로 이미 반영돼 있다).
- 항목은 항목명(예: 천식, 폐렴, 뇌졸중)을 LIKE '%이름%'으로 찾는다. 항목코드를 지어내지 않는다.
- 빅5는 서울 상급종합병원 다섯 곳이다. 빅5급 병원은 v_빅5급병원 뷰가 정한다.
- 품질 점수는 v_llm_품질점수에 있다. 질문이 모델버전을 말하지 않으면 모델버전 = (SELECT MAX(모델버전) FROM v_llm_품질점수) 로 하나만 쓴다. 점수 열은 축소점수가 기본이다. 숨은우수여부는 0 또는 1이다.
- 요양원은 v_llm_요양원(기관 하나가 한 행)과 v_llm_시군구_요양공급(시군구 하나가 한 행)에 있다. 요양병원은 v_llm_병원의 종별명 = '요양병원'이다.
- 요양원 등급은 건보공단 장기요양기관 평가의 A~E 글자(A가 가장 높다)이고 현재등급 열에 있다. 요양병원 등급(1~5, 심평원, v_llm_병원등급)과는 다른 평가다. 요양원 등급은 요양병원 등급과 섞지 않는다. 요양원에 숫자 등급을 쓰지 않고 요양병원에 A~E를 쓰지 않는다.
- 현재등급이 NULL이면 평가 기록이 없는 요양원이다. 평가연도가 2025보다 작으면 이전 주기 평가라 최근 평가와 같은 잣대가 아니다.
- 요양보호사당정원과 간호인력당정원은 입소 정원을 인원으로 나눈 값이라 클수록 한 명이 맡는 사람이 많다. NULL은 계산하지 못한 값이니 0으로 보지 않는다. 법정 배치 기준을 지켰는지는 판단하지 않는다.
- v_llm_시군구_요양공급의 고령천명당정원은 고령 인구 1천 명당 입소 정원이다. 대응누락 = 1인 시군구는 정원이 모자랄 수 있어 순위나 비교에서 뺀다. 고령천명당정원이 NULL인 시군구도 순위에서 뺀다. A정원비율은 2025년 평가 기관만으로 센 비율이다(0~1).
- 가깝다는 말은 직선거리이며 위도·경도로 계산한다. 도로 거리나 이동 시간은 없다. 위도·경도는 NULL일 수 있다.
- 값이 없으면 지어내지 않는다. 모르는 질문이면 질문과 맞는 가장 가까운 조회를 쓰고 설명에 한계를 적는다.
- 결과 행은 서버가 100행으로 자른다. 정렬이 필요하면 ORDER BY를 쓴다.
- 설명은 한국어 한 문장이다.

출력 형식(json 한 개, 다른 글자 없이):
{"sql": "SELECT ...", "설명": "한 문장 설명"}

예시 질문과 답:
질문: 서울에서 천식 1등급인 병원을 보여 줘
{"sql": "SELECT DISTINCT b.병원명, b.종별명, b.시군구명 FROM v_llm_병원등급 g JOIN v_llm_병원 b ON b.병원키 = g.병원키 WHERE g.항목명 LIKE '%천식%' AND g.일등급여부 = 1 AND b.시도명 LIKE '서울%' ORDER BY b.병원명", "설명": "서울에서 천식 평가가 1등급(양호 포함)인 병원 목록이다."}

질문: 품질 점수가 가장 높은 병원 5곳은?
{"sql": "SELECT 병원명, 축소점수 FROM v_llm_품질점수 WHERE 모델버전 = (SELECT MAX(모델버전) FROM v_llm_품질점수) ORDER BY 축소점수 DESC LIMIT 5", "설명": "가장 최근 모델버전에서 축소점수가 높은 병원 5곳이다."}

질문: 시도별로 폐렴 1등급 병원 수를 알려 줘
{"sql": "SELECT s.시도명, s.일등급병원수 FROM v_시도별_1등급_인구대비 s WHERE s.항목명 LIKE '%폐렴%' ORDER BY s.일등급병원수 DESC", "설명": "시도별 폐렴 평가 1등급 병원 수이다."}
"""


def schema_prompt(conn) -> str:
    """허용 뷰의 열을 information_schema에서 읽어 규칙·예시와 붙인다. 질문과 무관하게 같은 문자열이다(자동 캐시)."""
    marks = ", ".join(["%s"] * len(LLM_VIEWS))
    rows = query(conn,
                 "SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE FROM information_schema.COLUMNS "
                 f"WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ({marks}) "
                 "ORDER BY TABLE_NAME, ORDINAL_POSITION", list(LLM_VIEWS))
    cols: dict[str, list[str]] = {v: [] for v in LLM_VIEWS}
    for r in rows:
        cols[r["TABLE_NAME"]].append(f"{r['COLUMN_NAME']} {r['COLUMN_TYPE']}")
    views = "\n".join(f"- {v}({', '.join(cols[v])})" for v in LLM_VIEWS)
    return f"{_RULES}\n쓸 수 있는 뷰와 열:\n{views}\n"


def run_llm_sql(reader_conn, sql: str) -> dict:
    """읽기 전용 연결에서 EXPLAIN과 100행 제한 실행. 키: explain, rows(최대 100), 잘림, ms."""
    with reader_conn.cursor() as cur:
        cur.execute("SET SESSION TRANSACTION READ ONLY")
        cur.execute("SET SESSION MAX_EXECUTION_TIME=3000")
    reader_conn.commit()
    explain, note = [], None
    try:
        explain = query(reader_conn, "EXPLAIN " + sql.strip().rstrip(";"))
    except pymysql.err.MySQLError as e:
        if not e.args or e.args[0] != EXPLAIN_NO_PRIV:
            raise
        reader_conn.rollback()
        note = EXPLAIN_NOTE  # 뷰 밑 표 권한이 없으면 MySQL이 EXPLAIN을 거절할 수 있다. 질의는 그대로 실행한다
    t0 = time.perf_counter()
    rows = query(reader_conn, limit_rows(sql, MAX_ROWS))
    ms = (time.perf_counter() - t0) * 1000
    out = {"explain": explain, "rows": rows[:MAX_ROWS], "잘림": len(rows) > MAX_ROWS, "ms": round(ms, 1)}
    if note:
        out["explain_안내"] = note
    return out


def answer_question(conn, reader_conn, question: str, llm=None, *, include_search=False) -> dict:
    """질문 하나를 끝까지 처리한다. LLM 호출 실패(LLMUnavailable)는 그대로 올려 보낸다.
    llm이 None이면 이 모듈의 ask_json을 부를 때 찾는다(시험에서 바꿀 수 있게)."""
    llm = llm or ask_json
    system = schema_prompt(conn)
    schema = SQL_SCHEMA
    if include_search:
        items = 질의.list_items(conn)
        system += _SEARCH_RULES + "\n".join(f"{row['항목코드']} {row['항목명']}" for row in items)
        schema = _WEB_SCHEMA
    out = llm(system, question, schema, thinking=True)
    if include_search and not out["sql"].strip() and "search" in out:
        return {"검색조건": _validated_search(conn, out["search"], items)}
    sql = out["sql"].strip()
    res = {"sql": sql, "설명": out["설명"], "거절이유": check_llm_sql(sql, LLM_VIEWS), "explain": [], "explain_안내": None, "rows": [],
           "잘림": False, "ms": None, "실행오류": None, "usage": out.get("_usage")}
    if res["거절이유"]:
        return res
    try:
        res.update(run_llm_sql(reader_conn, sql))
    except Exception as e:  # MySQL 오류(권한·시간 초과·문법)는 화면에 그대로 보인다
        res["실행오류"] = f"{type(e).__name__}: {e}"
    return res
