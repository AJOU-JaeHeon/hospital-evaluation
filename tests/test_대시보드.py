import pytest, streamlit as st
from pathlib import Path
from streamlit.testing.v1 import AppTest
from 앱.질의 import dashboard_summary, sido_first_grade_counts, type_distribution, score_histogram, hidden_hospitals

ROOT = Path(__file__).resolve().parent.parent
DISCLAIMER = "등급은 심평원 적정성 평가(과정 지표 중심) 결과이며, 품질 점수는 이 등급들을 요약한 참고 지표입니다."

@pytest.fixture(autouse=True)
def fresh_connection(monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    st.cache_resource.clear()
    yield
    st.cache_resource.clear()

def test_summary_counts_come_from_db(sample_db):
    s = dashboard_summary(sample_db)
    assert s["병원수"] == 5 and s["품질점수_병원수"] == 4 and s["숨은우수_병원수"] == 0
    assert s["평가항목수"] == 22 and s["인구_적재월"] is None

def test_sido_counts_list_all_17_and_sum_matches(sample_db):
    rows = sido_first_grade_counts(sample_db, "12")
    assert len(rows) == 17 and sum(r["일등급병원수"] for r in rows) == 3   # 항목 12 등급 1: A, U, P

def test_type_distribution_sums_to_hospital_count(sample_db):
    assert sum(r["병원수"] for r in type_distribution(sample_db)) == dashboard_summary(sample_db)["병원수"]

def test_score_histogram_covers_scored_hospitals_and_big5(sample_db):
    h = score_histogram(sample_db, bins=4)
    assert sum(h["병원수"]) == 4 and len(h["구간경계"]) == 5 and len(h["빅5점수"]) == 2

def test_hidden_hospitals_empty_in_fixture(sample_db):
    assert hidden_hospitals(sample_db) == []

def test_home_dashboard_renders_with_disclaimer_and_population_notice(sample_db):
    at = AppTest.from_file(str(ROOT / "앱" / "app.py")).run(timeout=60)
    assert not at.exception
    assert any(DISCLAIMER in c.value for c in at.caption)
    assert any("인구 자료가 아직 적재되지 않았습니다" in m.value for m in at.info)

def test_scenario_page_renders_eight_scenarios(sample_db):
    at = AppTest.from_file(str(ROOT / "앱" / "pages" / "6_시연_시나리오.py")).run(timeout=60)
    assert not at.exception
    assert len(at.button) == 8 and any(DISCLAIMER in c.value for c in at.caption)

SCENARIO = str(ROOT / "앱" / "pages" / "6_시연_시나리오.py")
HOME = str(ROOT / "앱" / "app.py")

def test_scenario_missing_names_are_disabled_with_notice(sample_db):
    # 시험 DB에는 목포시·숨은 우수 병원·시연사용자2가 없다. 오류 없이 막고 안내한다.
    at = AppTest.from_file(SCENARIO).run(timeout=60)
    assert not at.exception
    disabled = {b.key: b.disabled for b in at.button}
    assert disabled["시나리오_1"] and disabled["시나리오_3"] and disabled["시나리오_5"]
    assert not disabled["시나리오_2"] and not disabled["시나리오_4"]
    assert any("목포시" in m.value for m in at.info)
    # 시나리오 6(화면 7)은 DB에서 찾을 값이 없어 항상 켜져 있고, 7(설명)은 숨은 우수 병원이 없으면 막힌다
    assert not disabled["시나리오_6"] and disabled["시나리오_7"]
    # 시나리오 8(화면 8)은 대전 동구가 시험 DB에 없어 막힌다
    assert disabled["시나리오_8"]

def test_scenario_button_sets_widget_keys_and_switches(sample_db, monkeypatch):
    calls = []
    monkeypatch.setattr(st, "switch_page", lambda page, *a, **k: calls.append(page))
    at = AppTest.from_file(SCENARIO).run(timeout=60)
    at.button(key="시나리오_2").click().run(timeout=60)
    assert at.session_state["시도"] == "260000" and at.session_state["시군구"] == "260001"   # 울산 동구
    assert len(calls) == 1 and "2_서울_대신_여기" in str(calls[0])
    at.button(key="시나리오_4").click().run(timeout=60)
    assert at.session_state["항목"] == "12" and "4_지역_통계" in str(calls[-1])

def test_scenario_6_fills_question_and_goes_to_page7(sample_db, monkeypatch):
    from 앱.자연어 import EXAMPLES
    calls = []
    monkeypatch.setattr(st, "switch_page", lambda page, *a, **k: calls.append(page))
    at = AppTest.from_file(SCENARIO).run(timeout=60)
    at.button(key="시나리오_6").click().run(timeout=60)
    assert at.session_state["질문"] == EXAMPLES[0] and "7_자연어_질문" in str(calls[-1])

def test_scenario_uses_hidden_hospital_and_user_from_db(sample_db, monkeypatch):
    from db import execute
    execute(sample_db, "UPDATE 병원품질점수 SET 규모예측점수 = 0.2, 잔차 = 0.9, 숨은우수여부 = TRUE WHERE 병원키 = 'U'")
    execute(sample_db, "INSERT INTO 사용자 (사용자번호, 이름, 거주시군구코드) VALUES (2, '시연사용자2', '110001')")
    calls = []
    monkeypatch.setattr(st, "switch_page", lambda page, *a, **k: calls.append(page))
    at = AppTest.from_file(SCENARIO).run(timeout=60)
    at.button(key="시나리오_3").click().run(timeout=60)
    assert at.session_state["선택병원키"] == "U" and "3_병원_상세" in str(calls[-1])
    # 시나리오 5는 시나리오 1의 병원(목포시)이 없어 막힌다
    assert at.button(key="시나리오_5").disabled
    # 시나리오 7(화면 3 설명)은 시나리오 3과 같은 숨은 우수 병원으로 열린다
    assert not at.button(key="시나리오_7").disabled
    at.button(key="시나리오_7").click().run(timeout=60)
    assert at.session_state["선택병원키"] == "U" and "3_병원_상세" in str(calls[-1])

def test_scenario_8_opens_page8_with_sggu(sample_db, monkeypatch):
    from db import execute
    execute(sample_db, "INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명, 대표위도, 대표경도) VALUES ('250004', '250000', '대전동구', 36.3, 127.4)")
    calls = []
    monkeypatch.setattr(st, "switch_page", lambda page, *a, **k: calls.append(page))
    at = AppTest.from_file(SCENARIO).run(timeout=60)
    assert not at.button(key="시나리오_8").disabled
    at.button(key="시나리오_8").click().run(timeout=60)
    assert at.session_state["시도"] == "250000" and at.session_state["시군구"] == "250004"
    assert at.session_state["보기"] == "둘 다" and "8_부모님_모실_곳" in str(calls[-1])

def test_home_lists_hidden_hospital_and_population_month(sample_db, monkeypatch):
    from db import execute
    execute(sample_db, "UPDATE 병원품질점수 SET 규모예측점수 = 0.2, 잔차 = 0.9, 숨은우수여부 = TRUE WHERE 병원키 = 'U'")
    execute(sample_db, "INSERT INTO 인구 (시군구코드, 통계연월, 총인구수, 세대수) VALUES ('110001', '202609', 1000, 400)")
    assert dashboard_summary(sample_db)["인구_적재월"] == "202609"
    assert [r["병원키"] for r in hidden_hospitals(sample_db)] == ["U"]
    calls = []
    monkeypatch.setattr(st, "switch_page", lambda page, *a, **k: calls.append(page))
    at = AppTest.from_file(HOME).run(timeout=60)
    assert not at.exception
    assert not any("인구 자료가 아직 적재되지 않았습니다" in m.value for m in at.info)
    at.button(key="숨은우수_U").click().run(timeout=60)
    assert at.session_state["선택병원키"] == "U" and "3_병원_상세" in str(calls[-1])
