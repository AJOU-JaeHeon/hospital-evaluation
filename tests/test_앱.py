import pytest, streamlit as st
from pathlib import Path
from streamlit.testing.v1 import AppTest
from 앱.연결 import get_conn

ROOT = Path(__file__).resolve().parent.parent
PAGES = [str(ROOT/"앱"/"app.py")] + [str(ROOT/"앱"/"pages"/p) for p in ["1_질환별_1등급_찾기.py","2_서울_대신_여기.py",
         "3_병원_상세.py","4_지역_통계.py","5_관심_병원.py"]]
DISCLAIMER = "등급은 심평원 적정성 평가(과정 지표 중심) 결과이며, 품질 점수는 이 등급들을 요약한 참고 지표입니다."

@pytest.fixture(autouse=True)
def fresh_connection(monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    st.cache_resource.clear()
    yield
    try:
        get_conn().close()
    except Exception:
        pass
    st.cache_resource.clear()

def test_every_page_renders_with_disclaimer(sample_db, monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    for p in PAGES:
        at = AppTest.from_file(p).run(timeout=30)
        assert not at.exception, p
        assert any(DISCLAIMER in c.value for c in at.caption), p

def test_page1_empty_message(sample_db, monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    at = AppTest.from_file(PAGES[1]).run(timeout=30)
    at.selectbox(key="항목").select("12")
    at.selectbox(key="시도").select("110000").run()       # 시군구 선택지가 그 시도로 바뀐다
    at.selectbox(key="시군구").select("110001")
    at.selectbox(key="반경").select(1).run()      # 종로 1km 안에 대장암 1등급 없음(A는 약 1.9km)
    assert any("조건에 맞는 병원이 없습니다" in m.value for m in at.info)

def test_page3_without_selection(sample_db):
    at = AppTest.from_file(PAGES[3]).run(timeout=30)
    assert any("목록에서 병원을 먼저 선택하세요" in m.value for m in at.info)
    assert any(DISCLAIMER in c.value for c in at.caption)

def test_page3_not_evaluated(sample_db):
    at = AppTest.from_file(PAGES[3])
    at.session_state["선택병원키"] = "B"          # fixture 병원 B는 병원_평가 행이 없다
    at.run(timeout=30)
    assert any("평가 대상 아님" in m.value for m in at.info)
