"""LLM용 뷰(sql/09_LLM뷰.sql)와 읽기 전용 계정(hospital_reader) 시험."""
import pymysql
import pytest

from db import LLM_VIEWS, connect_reader, query


def test_llm_views_exist_and_counts(sample_db):
    assert query(sample_db, "SELECT COUNT(*) n FROM v_llm_병원")[0]["n"] == 5
    assert query(sample_db, "SELECT COUNT(*) n FROM v_llm_품질점수")[0]["n"] == 4
    rows = query(sample_db, "SELECT 병원키 FROM v_llm_병원등급 WHERE 항목코드='12' AND 일등급여부=1")
    assert {r["병원키"] for r in rows} == {"A", "U", "P"}


def test_llm_grade_view_counts_asthma_good_as_first_grade(sample_db):
    r = query(sample_db, "SELECT 일등급여부 FROM v_llm_병원등급 WHERE 병원키='P' AND 항목코드='16'")
    assert [x["일등급여부"] for x in r] == [1]
    r = query(sample_db, "SELECT 일등급여부 FROM v_llm_병원등급 WHERE 병원키='S' AND 항목코드='12'")
    assert [x["일등급여부"] for x in r] == [0]


def test_llm_views_hide_users(sample_db):
    rows = query(sample_db, "SELECT TABLE_NAME, VIEW_DEFINITION FROM information_schema.VIEWS "
                            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME LIKE 'v\\_llm\\_%'")
    assert len(rows) == 5
    for r in rows:
        assert "사용자" not in r["VIEW_DEFINITION"], r["TABLE_NAME"]
        assert "관심병원" not in r["VIEW_DEFINITION"], r["TABLE_NAME"]


def test_llm_views_constant_matches_db(sample_db):
    assert len(LLM_VIEWS) == 8
    assert LLM_VIEWS[-2:] == ("v_llm_요양원", "v_llm_시군구_요양공급")
    rows = query(sample_db, "SELECT TABLE_NAME FROM information_schema.VIEWS WHERE TABLE_SCHEMA = DATABASE()")
    assert set(LLM_VIEWS) <= {r["TABLE_NAME"] for r in rows}


@pytest.fixture
def reader(sample_db):
    try:
        conn = connect_reader("hospital_test")
    except (KeyError, pymysql.err.OperationalError):
        pytest.skip("hospital_reader 계정 없음 — Task 18 Step 5")
    yield conn
    conn.close()


def test_reader_can_select_views(reader):
    rows = query(reader, "SELECT COUNT(*) n FROM v_llm_병원")
    assert rows[0]["n"] == 5


def test_reader_cannot_update(reader):
    with pytest.raises(pymysql.err.OperationalError) as e:
        query(reader, "UPDATE v_llm_병원 SET 병원명='x'")
    assert e.value.args[0] == 1142


def test_reader_cannot_read_users(reader):
    with pytest.raises(pymysql.err.OperationalError) as e:
        query(reader, "SELECT * FROM 사용자")
    assert e.value.args[0] == 1142


# ===== Task 30: 요양원 뷰 2개 =====
import json  # noqa: E402
from pathlib import Path  # noqa: E402

from db import run_sql_file  # noqa: E402
from 적재.장기요양_적재 import load_ltc  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def ltc(sample_db, tmp_path):
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, FIX / "장기요양_소규모.xlsx", tmp_path)
    return sample_db


def test_ltc_views_hide_users(sample_db):
    rows = query(sample_db, "SELECT TABLE_NAME, VIEW_DEFINITION FROM information_schema.VIEWS "
                            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('v_llm_요양원', 'v_llm_시군구_요양공급')")
    assert {r["TABLE_NAME"] for r in rows} == {"v_llm_요양원", "v_llm_시군구_요양공급"}
    for r in rows:
        for banned in ("사용자", "관심병원", "관심요양기관"):
            assert banned not in r["VIEW_DEFINITION"], (r["TABLE_NAME"], banned)
    for v in LLM_VIEWS:  # 뷰 8개 모두 사용자 표를 직접 읽지 않는다
        cols = {r["COLUMN_NAME"] for r in query(sample_db, "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                                                          "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s", (v,))}
        assert not ({"이메일", "사용자번호", "메모"} & cols), v


def test_ltc_views_columns_and_rows(ltc):
    cols = [r["COLUMN_NAME"] for r in query(ltc, "SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
                                                 "AND TABLE_NAME = 'v_llm_요양원' ORDER BY ORDINAL_POSITION")]
    assert cols == ["기관코드", "기관명", "시도명", "시군구명", "유형명", "입소정원", "요양보호사당정원",
                    "간호인력당정원", "현재등급", "평가연도", "연속A"]
    rows = query(ltc, "SELECT * FROM v_llm_요양원 WHERE 기관명 = '시험요양원1'")
    assert len(rows) == 1 and rows[0]["시군구명"] and rows[0]["현재등급"] in "ABCDE"
    # 평가 없는 기관은 현재등급이 NULL, 비율 NULL은 0이 아니다
    assert query(ltc, "SELECT 현재등급 FROM v_llm_요양원 WHERE 기관명 = '시험요양원3'")[0]["현재등급"] is None
    assert query(ltc, "SELECT 간호인력당정원 FROM v_llm_요양원 WHERE 기관명 = '시험공동생활가정2'")[0]["간호인력당정원"] is None
    sup_cols = {r["COLUMN_NAME"] for r in query(ltc, "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                                                     "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'v_llm_시군구_요양공급'")}
    base_cols = {r["COLUMN_NAME"] for r in query(ltc, "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                                                      "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'v_시군구_요양공급'")}
    assert sup_cols == base_cols | {"시도명", "시군구명"}
    n = query(ltc, "SELECT COUNT(*) n FROM v_llm_시군구_요양공급")[0]["n"]
    assert n == query(ltc, "SELECT COUNT(*) n FROM v_시군구_요양공급")[0]["n"]


def test_ltc_prompt_rule(sample_db):
    from 앱.자연어 import schema_prompt
    p = schema_prompt(sample_db)
    assert "A~E" in p and "요양병원 등급과 섞지 않는다" in p
    assert "- v_llm_요양원(" in p and "- v_llm_시군구_요양공급(" in p and "현재등급" in p


def test_reader_can_select_ltc_views(reader):
    for v in ("v_llm_요양원", "v_llm_시군구_요양공급"):
        query(reader, f"SELECT COUNT(*) n FROM {v}")
