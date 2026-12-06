"""원본 파일을 읽어 hospital DB에 적재한다. 변환 함수는 순수 함수이고 DB 접근은 main()과 insert_*에만 있다."""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import (SQL_DIR, connect, execute, insert_many, query, require_yes, run_sql_file,  # noqa: E402
                target_db_name)
from 설계.검사 import DATA_DIR  # noqa: E402
from 적재.정제 import SIDO_SHORT, assign_sido, parse_grade, total_beds, unify_sggu_code  # noqa: E402

HIRA_DIR = DATA_DIR / "파일_전국병의원약국현황_20260930"
DISEASE_FILE = DATA_DIR / "빅데이터개방시스템_질병통계" / "HIRA_3단상병_요양기관소재지별_2021_2025.csv"
EVAL_FILE = DATA_DIR / "api_20261103" / "병원평가_전체.json"
SIDO_BY_SHORT = {v: k for k, v in SIDO_SHORT.items()}
RESULT_DIR = ROOT / "결과"

HIRA_FILES = {
    "병원": "1.병원정보서비스(2026.9.).csv",
    "시설": "3.의료기관별상세정보서비스_01_시설정보(2026.9.).csv",
    "진료과목": "5.의료기관별상세정보서비스_03_진료과목정보(2026.9.).csv",
    "장비": "7.의료기관별상세정보서비스_05_의료장비정보(2026.9.).csv",
    "간호등급": "9.의료기관별상세정보서비스_07_간호등급정보(2026.9.).csv",
}

# kind → (원본 열 이름들, 값 열 변환). 열 순서는 테이블 명세서 순서.
_CHILD = {
    "진료과목": ("진료과목코드", "과목별 전문의수", int),
    "장비": ("장비코드", "장비대수", int),
    "간호등급": ("유형코드", "간호등급", str),
}
_CHILD_TABLE = {"진료과목": "병원_진료과목", "장비": "병원_장비", "간호등급": "병원_간호등급"}
_CHILD_COLS = {"진료과목": ["병원키", "과목코드", "전문의수"], "장비": ["병원키", "장비코드", "대수"],
               "간호등급": ["병원키", "유형코드", "등급"]}
HOSPITAL_COLS = ["병원키", "병원명", "종별코드", "시군구코드", "주소", "전화번호", "개설일", "총의사수",
                 "의과전문의수", "총병상수", "위도", "경도"]


def read_hira_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(HIRA_DIR / name, encoding="cp949", dtype=str, keep_default_na=False)


def read_disease_csv() -> pd.DataFrame:
    return pd.read_csv(DISEASE_FILE, encoding="utf-8-sig", dtype=str, keep_default_na=False)


def read_eval_json() -> list:
    return json.loads(EVAL_FILE.read_text(encoding="utf-8"))


def check_source_files():
    paths = [*(HIRA_DIR / filename for filename in HIRA_FILES.values()), DISEASE_FILE, EVAL_FILE]
    missing = [path for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError("필수 원본을 확인해 주세요. DB 변경 전에 중단했습니다.\n" +
                                "\n".join(str(path) for path in missing))


def _num(v):
    """빈칸이면 None, 아니면 float."""
    if v is None or str(v).strip() == "":
        return None
    return float(v)


def _blank_none(v):
    return None if v is None or str(v).strip() == "" else str(v).strip()


def build_sggu_rows(hosp: pd.DataFrame) -> list:
    """(시군구코드, 시도코드, 시군구명, None, 대표위도, 대표경도). 대표점은 좌표의 중앙값."""
    df = pd.DataFrame({
        "code": [unify_sggu_code(c) for c in hosp["시군구코드"]],
        "sido": hosp["시도코드"].tolist(),
        "name": hosp["시군구코드명"].tolist(),
        "lat": pd.to_numeric(hosp["좌표(Y)"], errors="coerce"),
        "lng": pd.to_numeric(hosp["좌표(X)"], errors="coerce"),
    })
    df["sido"] = [assign_sido(s, c) for s, c in zip(df["sido"], df["code"])]
    rows = []
    for code, g in df.groupby("code", sort=True):
        name = g["name"].value_counts().sort_index().sort_values(ascending=False, kind="stable").index[0]
        sido = g["sido"].value_counts().index[0]
        lat, lng = g["lat"].median(), g["lng"].median()
        rows.append((code, sido, name, None,
                     None if pd.isna(lat) else round(float(lat), 6),
                     None if pd.isna(lng) else round(float(lng), 6)))
    return rows


def build_code_rows(df: pd.DataFrame, code_col: str, name_col: str) -> list:
    """코드 테이블 행. 코드별 1행(원본에서 코드와 이름은 1:1)."""
    u = df[[code_col, name_col]].drop_duplicates()
    assert u[code_col].is_unique, f"{code_col}에 이름이 둘 이상인 코드가 있다"
    return sorted((str(c), str(n)) for c, n in zip(u[code_col], u[name_col]))


def build_hospital_rows(hosp: pd.DataFrame, facility: pd.DataFrame):
    """병원 행(위치 제외)과 제외 사유 Counter. 좌표 결측은 '좌표없음'으로 뺀다."""
    beds = {}
    for rec in facility.to_dict("records"):
        beds[rec["암호화요양기호"]] = total_beds(rec)
    rows, ex = [], Counter()
    for r in hosp.to_dict("records"):
        lat, lng = _num(r["좌표(Y)"]), _num(r["좌표(X)"])
        if lat is None or lng is None:
            ex["좌표없음"] += 1
            continue
        key = r["암호화요양기호"]
        rows.append((key, r["요양기관명"], r["종별코드"], unify_sggu_code(r["시군구코드"]),
                     _blank_none(r["주소"]), _blank_none(r["전화번호"]), _blank_none(r["개설일자"]),
                     int(r["총의사수"]), int(r["의과전문의 인원수"]), beds.get(key, 0),
                     round(lat, 6), round(lng, 6)))
    return rows, ex


def insert_hospitals(conn, rows: list) -> int:
    """위치는 위도·경도로 만든다. POINT(위도 경도) 순서(MySQL SRID 4326)."""
    sql = ("INSERT INTO 병원 (병원키, 병원명, 종별코드, 시군구코드, 주소, 전화번호, 개설일, 총의사수, "
           "의과전문의수, 총병상수, 위도, 경도, 위치) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
           "ST_GeomFromText(CONCAT('POINT(', %s, ' ', %s, ')'), 4326))")
    data = [tuple(r) + (r[10], r[11]) for r in rows]
    with conn.cursor() as cur:
        for i in range(0, len(data), 5000):
            cur.executemany(sql, data[i:i + 5000])
    conn.commit()
    return len(data)


def build_child_rows(df: pd.DataFrame, valid_keys, kind: str):
    code_col, val_col, conv = _CHILD[kind]
    rows, ex = [], Counter()
    for key, code, val in zip(df["암호화요양기호"], df[code_col], df[val_col]):
        if key not in valid_keys:
            ex["병원없음"] += 1
            continue
        rows.append((key, code, conv(val)))
    return rows, ex


def build_eval_rows(records: list, valid_keys):
    """asmGrdNN 칸을 (병원키, 'NN', 결과구분, 등급)으로 푼다. 판정 순서: 병원없음 → 값0 → 기타값."""
    rows, ex = [], Counter()
    pat = re.compile(r"^asmGrd(\d{2})$")
    for rec in records:
        key = rec.get("ykiho")
        for col, raw in rec.items():
            m = pat.match(col)
            if not m:
                continue
            if key not in valid_keys:
                ex["병원없음"] += 1
                continue
            parsed = parse_grade(raw)
            if parsed is None:
                try:
                    zero = float(raw) == 0 and not isinstance(raw, bool)
                except (TypeError, ValueError):
                    zero = False
                ex["값0" if zero else "기타값"] += 1
                continue
            rows.append((key, m.group(1), parsed[0], parsed[1]))
    return rows, ex


def build_disease_rows(df: pd.DataFrame):
    """(시도별 행, 전국 행). '계'는 전국."""
    sido_rows, nat_rows = [], []
    for r in df.to_dict("records"):
        year, pat, days, cost = (int(r["심사년도"]), int(r["환자수"]), int(r["내원일수"]),
                                 int(r["요양급여비용총액_천원"]))
        if r["요양기관소재지"] == "계":
            nat_rows.append((r["상병코드"], year, pat, days, cost))
        else:
            sido_rows.append((r["상병코드"], SIDO_BY_SHORT[r["요양기관소재지"]], year, pat, days, cost))
    return sido_rows, nat_rows


def reset_schema(conn, expected_db):
    """연결된 DB의 모든 테이블을 지우고 DDL·코드입력으로 다시 만든다.

    연결된 DB(SELECT DATABASE())가 expected_db가 아니면 아무것도 지우지 않고 RuntimeError를 낸다.
    """
    current = query(conn, "SELECT DATABASE() AS d")[0]["d"]
    if current != expected_db:
        raise RuntimeError(f"연결된 DB가 {current!r}인데 지우려는 DB는 {expected_db!r}다. 아무것도 지우지 않았다.")
    with conn.cursor() as cur:
        cur.execute("SET FOREIGN_KEY_CHECKS=0")
        cur.execute("SELECT table_name AS t FROM information_schema.tables WHERE table_schema=DATABASE()")
        for r in cur.fetchall():
            cur.execute(f"DROP TABLE IF EXISTS `{r['t']}`")
        cur.execute("SET FOREIGN_KEY_CHECKS=1")
    conn.commit()
    run_sql_file(conn, SQL_DIR / "01_DDL.sql")
    run_sql_file(conn, SQL_DIR / "02_코드입력.sql")


def run_ltc_step(conn, raw_dir=None, xlsx=None):
    """장기요양 단계. 평가 원본 JSON(결과/원본/장기요양평가_*.json)이나 엑셀이 없으면 건너뛴다."""
    from 적재 import 장기요양_적재 as ltc
    raw_dir = Path(raw_dir) if raw_dir else ltc.RAW_DIR
    xlsx = Path(xlsx) if xlsx else ltc.XLSX_DEFAULT
    if not list(raw_dir.glob("장기요양평가_*.json")) or not xlsx.exists():
        print("장기요양 원본이 없어 건너뜁니다", flush=True)
        return None
    st = ltc.load_ltc(conn, xlsx, raw_dir)
    print(f"장기요양 적재: 기관 {st['기관수']:,}, 평가 {st['평가행수']:,}, 영역점수 {st['영역점수행수']:,}", flush=True)
    return st


def main(argv=None) -> None:
    db_name = target_db_name()
    require_yes(argv, f"경고: `{db_name}` DB의 모든 테이블을 지우고 원본에서 다시 만든다. "
                      "인구, 병원품질점수·품질모델_항목, 시연 사용자·관심병원도 함께 지워진다. "
                      "결과/_적재시간.json도 다시 쓴다.")
    check_source_files()
    t0 = time.time()
    hosp = read_hira_csv(HIRA_FILES["병원"])
    fac = read_hira_csv(HIRA_FILES["시설"])
    dept = read_hira_csv(HIRA_FILES["진료과목"])
    equip = read_hira_csv(HIRA_FILES["장비"])
    nurse = read_hira_csv(HIRA_FILES["간호등급"])
    disease = read_disease_csv()
    records = read_eval_json()

    conn = connect(db_name)
    try:
        reset_schema(conn, db_name)
        n = {}
        n["시군구"] = insert_many(conn, "시군구", ["시군구코드", "시도코드", "시군구명", "행정기관코드",
                                                  "대표위도", "대표경도"], build_sggu_rows(hosp))
        n["진료과목"] = insert_many(conn, "진료과목", ["과목코드", "과목명"],
                                    build_code_rows(dept, "진료과목코드", "진료과목코드명"))
        n["장비"] = insert_many(conn, "장비", ["장비코드", "장비명"],
                                build_code_rows(equip, "장비코드", "장비코드명"))
        n["간호등급유형"] = insert_many(conn, "간호등급유형", ["유형코드", "유형명"],
                                        build_code_rows(nurse, "유형코드", "유형코드명"))
        t1 = time.time()
        h_rows, _ = build_hospital_rows(hosp, fac)
        n["병원"] = insert_hospitals(conn, h_rows)
        print(f"병원 {n['병원']:,}행 {time.time() - t1:.1f}초", flush=True)
        keys = {r[0] for r in h_rows}
        for kind, df in (("진료과목", dept), ("장비", equip), ("간호등급", nurse)):
            rows, _ = build_child_rows(df, keys, kind)
            n[_CHILD_TABLE[kind]] = insert_many(conn, _CHILD_TABLE[kind], _CHILD_COLS[kind], rows)
        e_rows, _ = build_eval_rows(records, keys)
        n["병원_평가"] = insert_many(conn, "병원_평가", ["병원키", "항목코드", "결과구분", "등급"], e_rows)
        s_rows, nat_rows = build_disease_rows(disease)
        n["질병통계"] = insert_many(conn, "질병통계", ["상병코드", "시도코드", "연도", "환자수", "내원일수",
                                                      "요양급여비용_천원"], s_rows)
        n["질병통계_전국"] = insert_many(conn, "질병통계_전국", ["상병코드", "연도", "환자수", "내원일수",
                                                              "요양급여비용_천원"], nat_rows)
        run_sql_file(conn, SQL_DIR / "06_필요역량.sql")
        run_sql_file(conn, SQL_DIR / "07_빅5.sql")
        run_sql_file(conn, SQL_DIR / "03_인덱스.sql")
        run_sql_file(conn, SQL_DIR / "04_뷰.sql")
        run_sql_file(conn, SQL_DIR / "09_LLM뷰.sql")
        run_ltc_step(conn)
    finally:
        conn.close()
    elapsed = time.time() - t0
    RESULT_DIR.mkdir(exist_ok=True)
    (RESULT_DIR / "_적재시간.json").write_text(json.dumps({"elapsed_sec": round(elapsed, 1)}), encoding="utf-8")
    print(f"적재 완료 {elapsed:.1f}초", n, flush=True)


if __name__ == "__main__":
    main()
