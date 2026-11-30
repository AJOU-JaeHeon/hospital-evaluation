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
    assert len(rows) == 3
    for r in rows:
        assert "사용자" not in r["VIEW_DEFINITION"], r["TABLE_NAME"]
        assert "관심병원" not in r["VIEW_DEFINITION"], r["TABLE_NAME"]


def test_llm_views_constant_matches_db(sample_db):
    assert len(LLM_VIEWS) == 6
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
