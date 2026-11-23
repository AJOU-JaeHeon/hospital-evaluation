"""4단계 물리적 설계 실측: EXPLAIN, 용량, 반응 시간.

사용: python -m 분석.explain_비교
hospital DB에서 바꾸는 것은 추가 인덱스 둘의 INVISIBLE/VISIBLE과 ANALYZE TABLE 통계뿐이다.
데이터는 지우거나 고치지 않는다. 결과는 표준 출력(마크다운 표)과 결과/_explain측정.json에 쓴다.
"""
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import SQL_DIR, connect, load_sql, query, run_sql_file  # noqa: E402
from 분석.품질점수 import MODEL_VERSION  # noqa: E402

REPEAT = 5  # 질의마다 재는 횟수(맨 앞 준비 실행 1회는 따로 두고 평균에 넣지 않는다)
TARGETS = ["1_1등급찾기", "1_반경내_1등급찾기", "4_인구대비"]
INDEXES = [("병원_평가", "ix_평가_항목등급"), ("병원", "sx_병원_위치")]
WRITE_QUERIES = {"5_등록", "5_삭제"}


def explain(conn, sql: str, params: dict) -> list[dict]:
    """EXPLAIN 결과 행을 돌려준다. 값은 바인딩한다."""
    return query(conn, "EXPLAIN " + sql, params)


def measured_sizes(conn) -> list[dict]:
    """BASE TABLE마다 ANALYZE TABLE 뒤 실제 레코드 수와 크기를 잰다.
    레코드 수는 COUNT(*)다(table_rows는 InnoDB 추정치라 쓰지 않는다)."""
    with conn.cursor() as cur:
        cur.execute("SET SESSION information_schema_stats_expiry = 0")
    names = [r["table_name"] for r in query(
        conn, "SELECT table_name AS table_name FROM information_schema.tables "
              "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' ORDER BY table_name")]
    out = []
    for t in names:
        query(conn, f"ANALYZE TABLE `{t}`")  # 테이블 이름은 information_schema에서 읽은 값
        n = query(conn, f"SELECT COUNT(*) AS n FROM `{t}`")[0]["n"]
        s = query(conn, "SELECT avg_row_length AS avg_row_length, data_length AS data_length, index_length AS index_length FROM information_schema.tables "
                        "WHERE table_schema = DATABASE() AND table_name = %s", (t,))[0]
        out.append({"테이블": t, "레코드수": int(n), "평균레코드_B": int(s["avg_row_length"]),
                    "데이터_MB": round(int(s["data_length"]) / 1_048_576, 2),
                    "인덱스_MB": round(int(s["index_length"]) / 1_048_576, 2)})
    return out


def time_ms(conn, sql: str, params: dict, repeat: int = REPEAT) -> dict:
    """준비 실행 1회(평균에서 뺀다) 뒤 repeat회를 재서 평균·최소·최대(ms)를 돌려준다."""
    query(conn, sql, params)
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        query(conn, sql, params)
        ts.append((time.perf_counter() - t0) * 1000)
    return {"평균_ms": round(statistics.mean(ts), 1), "최소_ms": round(min(ts), 1),
            "최대_ms": round(max(ts), 1)}


def first_line(sql: str) -> str:
    return sql.splitlines()[0]


def params_table(conn) -> dict:
    """Task 14 매개변수 표대로 만든 매개변수. 대장암 12, 목포시 360300, 반경 50km, 울산 동구 260002."""
    hosp = query(conn, "SELECT 병원키 FROM 병원 WHERE 병원명 = %s LIMIT 1", ("전남대학교병원",))[0]["병원키"]
    user = query(conn, "SELECT MIN(사용자번호) AS u FROM 사용자")[0]["u"]
    return {"항목코드": "12", "시도코드": "36", "시군구코드": "360300", "반경_km": 50.0,
            "limit": 20, "max_km": 300.0, "모델버전": MODEL_VERSION, "병원키": hosp,
            "사용자번호": user, "메모": None,
            "lat1": 37.5665, "lon1": 126.9780, "lat2": 35.1796, "lon2": 129.0756}


QUERY_PARAMS_OVERRIDE = {"2_빅5급_가까운": {"시군구코드": "260002"}, "2_산점도": {"시군구코드": "260002"}}


def explain_summary(plan: list[dict]) -> list[dict]:
    return [{"table": r["table"], "type": r["type"], "key": r["key"], "rows": r["rows"]} for r in plan]


def forced_spatial_sql(sql: str) -> str:
    """측정용 변형: 병원을 공간 인덱스로 먼저 읽도록 조인 순서와 인덱스를 강제한다. 커밋된 SQL 파일은 바꾸지 않는다."""
    out = sql.replace("SELECT h.병원키", "SELECT /*+ JOIN_ORDER(g, h, e) */ h.병원키", 1)
    out = out.replace("JOIN 병원 h\n  ON MBRContains", "JOIN 병원 h FORCE INDEX (sx_병원_위치)\n  ON MBRContains")
    assert out != sql and "FORCE INDEX" in out and "JOIN_ORDER" in out
    return out


def compare_forced_spatial(conn, p: dict) -> list[dict]:
    """1_반경내_1등급찾기를 옵티마이저 선택(A)과 공간 인덱스 강제(B)로 비교한다. 읽기 전용."""
    sql = load_sql("질의/1_반경내_1등급찾기.sql")
    forced = forced_spatial_sql(sql)
    cases = [("360300", "목포시", 1.0), ("360300", "목포시", 10.0), ("360300", "목포시", 50.0),
             ("360300", "목포시", 100.0), ("110001", "강남구", 1.0), ("110001", "강남구", 10.0),
             ("110001", "강남구", 50.0)]
    out = []
    for code, name, km in cases:
        pp = {**p, "시군구코드": code, "반경_km": km}
        row = {"시군구": name, "반경_km": km}
        for label, s in (("A", sql), ("B", forced)):
            plan = explain(conn, s, pp)
            first = [r for r in plan if r["table"] in ("e", "h")][0]
            row[label] = {"병원 접근": [(r["table"], r["type"], r["key"], r["rows"]) for r in plan if r["table"] in ("e", "h")],
                          "결과행수": len(query(conn, s, pp)), **time_ms(conn, s, pp)}
        out.append(row)
    return out


def screen_times(conn, p: dict) -> dict:
    """화면 하나가 부르는 앱 함수의 반응 시간(ms). 읽기 전용."""
    from 앱 import 질의 as q
    S = {
        "화면1 find_top_hospitals(대장암, 목포시, 반경 없음)": lambda: q.find_top_hospitals(conn, "12", "360300"),
        "화면1 find_top_hospitals(대장암, 목포시, 50km)": lambda: q.find_top_hospitals(conn, "12", "360300", 50),
        "화면2 near_big5_level(울산 동구)": lambda: q.near_big5_level(conn, "260002"),
        "화면2 scatter_points(울산 동구)": lambda: q.scatter_points(conn, "260002"),
        "화면3 hospital_detail(전남대학교병원)": lambda: q.hospital_detail(conn, p["병원키"]),
        "화면4 region_stats(대장암)": lambda: q.region_stats(conn, "12"),
        "화면5 list_favorites(첫 사용자)": lambda: q.list_favorites(conn, p["사용자번호"]),
    }
    out = {}
    for k, f in S.items():
        f()
        ts = []
        for _ in range(REPEAT):
            t0 = time.perf_counter()
            f()
            ts.append((time.perf_counter() - t0) * 1000)
        out[k] = {"평균_ms": round(statistics.mean(ts), 1), "최소_ms": round(min(ts), 1), "최대_ms": round(max(ts), 1)}
    return out


def extra_measurements(conn, p: dict) -> dict:
    """문서에 쓴 보조 수치를 저장하려고 따로 잰다. 읽기 전용.
    ① 항목 09·20에서 옵티마이저 선택(A)과 공간 인덱스 강제(B) 비교(강남구 10km)
    ② 사각지대가 느린 항목 16·17·24의 region_stats 전체 시간"""
    from 앱 import 질의 as q
    sql = load_sql("질의/1_반경내_1등급찾기.sql")
    forced = forced_spatial_sql(sql)
    out = {"항목별_공간인덱스_비교(강남구 10km)": {}, "region_stats": {}}
    for it in ("09", "20"):
        pp = {**p, "항목코드": it, "시군구코드": "110001", "반경_km": 10.0}
        out["항목별_공간인덱스_비교(강남구 10km)"][it] = {
            "A": time_ms(conn, sql, pp), "B": time_ms(conn, forced, pp),
            "결과행수": len(query(conn, sql, pp))}
    for it in ("16", "17", "24"):
        q.region_stats(conn, it)
        ts = []
        for _ in range(REPEAT):
            t0 = time.perf_counter()
            q.region_stats(conn, it)
            ts.append((time.perf_counter() - t0) * 1000)
        out["region_stats"][it] = {"평균_ms": round(statistics.mean(ts), 1), "최소_ms": round(min(ts), 1),
                                   "최대_ms": round(max(ts), 1)}
    return out


def main():
    conn = connect()
    p = params_table(conn)
    result = {"모델버전": MODEL_VERSION, "반복": REPEAT, "준비실행": 1}
    sqls = {n: load_sql(f"질의/{n}.sql") for n in TARGETS}

    def measure(label):
        res = {}
        for n in TARGETS:
            res[n] = {"plan": explain_summary(explain(conn, sqls[n], p)), **time_ms(conn, sqls[n], p)}
        result[label] = res

    try:
        # ① 인덱스 후(03_인덱스.sql 적용 상태)
        query(conn, "ANALYZE TABLE 병원_평가")
        query(conn, "ANALYZE TABLE 병원")
        measure("인덱스 후")
        # ② 추가 인덱스를 숨긴 인덱스 전
        run_sql_file(conn, SQL_DIR / "03_인덱스_숨김.sql")
        measure("인덱스 전(추가 인덱스 숨김)")
    finally:
        # ③ 둘 다 VISIBLE로 되돌린다
        for table, ix in INDEXES:
            try:
                query(conn, f"ALTER TABLE `{table}` ALTER INDEX `{ix}` VISIBLE")
            except Exception as e:  # 되돌리기 실패는 숨기지 않는다
                print("되돌리기 실패:", table, ix, e, file=sys.stderr)
                raise
    # ④ 사각지대는 항목마다 따로 잰다
    items = [r["항목코드"] for r in query(conn, load_sql("질의/0_항목목록.sql"))]
    sq = load_sql("질의/4_사각지대.sql")
    result["사각지대"] = {it: time_ms(conn, sq, {**p, "항목코드": it}) for it in items}
    # ⑤ 화면 질의 전체(인덱스 후 상태) 반응 시간과 EXPLAIN key
    allq = {}
    for f in sorted((SQL_DIR / "질의").glob("*.sql")):
        n = f.stem
        sql = f.read_text(encoding="utf-8")
        pp = {**p, **QUERY_PARAMS_OVERRIDE.get(n, {})}
        entry = {"처리": first_line(sql)}
        if n in WRITE_QUERIES:
            entry["key"] = "-"
        else:
            plan = explain(conn, sql, pp)
            entry["key"] = sorted({r["key"] for r in plan if r["key"]})
            entry["plan"] = explain_summary(plan)
            entry.update(time_ms(conn, sql, pp))
        allq[n] = entry
    result["질의"] = allq
    result["화면"] = screen_times(conn, p)
    result["공간인덱스_강제비교"] = compare_forced_spatial(conn, p)
    result["용량"] = measured_sizes(conn)
    idx = query(conn, "SELECT table_name AS t, index_name AS i, is_visible AS v FROM information_schema.statistics "
                      "WHERE table_schema = DATABASE() AND index_name IN ('ix_평가_항목등급','sx_병원_위치') "
                      "GROUP BY table_name, index_name, is_visible")
    result["끝상태"] = idx
    out = ROOT / "결과" / "_explain측정.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
    conn.close()


if __name__ == "__main__":
    if "--extra" in sys.argv:
        # 기존 결과 JSON에 보조 수치만 더한다(다른 값은 그대로 둔다)
        out = ROOT / "결과" / "_explain측정.json"
        data = json.loads(out.read_text(encoding="utf-8"))
        c = connect()
        data["추가측정"] = extra_measurements(c, params_table(c))
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(json.dumps(data["추가측정"], ensure_ascii=False, indent=1))
    else:
        main()
