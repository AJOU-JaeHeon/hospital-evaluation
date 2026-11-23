from pathlib import Path
from streamlit.testing.v1 import AppTest
from 앱.공통 import SOURCE_NOTICE
from test_앱 import PAGES, fresh_connection  # noqa: F401

NOTICE_FILE = Path(__file__).resolve().parents[2] / "02_데이터" / "데이터_목록.md"


def test_source_notice_matches_data_list():
    assert SOURCE_NOTICE in NOTICE_FILE.read_text(encoding="utf-8")


def test_page4_shows_source_notice(sample_db):
    at = AppTest.from_file(PAGES[4]).run(timeout=30)
    assert not at.exception
    assert any(SOURCE_NOTICE in c.value for c in at.caption)


def test_page3_no_score_message_for_unevaluated(sample_db):
    at = AppTest.from_file(PAGES[3])
    at.session_state["선택병원키"] = "S"
    at.run(timeout=30)
    assert any("품질 점수는 종합병원급(상급종합·종합병원)만 산출합니다" in m.value for m in at.info)
