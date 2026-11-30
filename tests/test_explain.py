from 분석.explain_비교 import explain, measured_sizes
from 분석.품질점수 import MODEL_VERSION
from db import ROOT, load_sql, run_sql_file, SQL_DIR


def test_explain_returns_plan_rows(sample_db):
    run_sql_file(sample_db, SQL_DIR / "03_인덱스.sql")
    params = {"항목코드": "12", "시군구코드": "260001", "반경_km": 100, "limit": 20, "모델버전": MODEL_VERSION}
    plan = explain(sample_db, load_sql("질의/1_반경내_1등급찾기.sql"), params)
    assert plan and {"table", "type", "key", "rows"} <= set(plan[0])


def test_measured_sizes_covers_all_tables(sample_db):
    assert len({r["테이블"] for r in measured_sizes(sample_db)}) == 30


def test_query_list_covers_all_sql_files():
    text = (ROOT / "결과" / "SQL질의목록.md").read_text(encoding="utf-8")
    missing = [p.name for p in (SQL_DIR / "질의").glob("*.sql") if p.name not in text]
    assert missing == []
