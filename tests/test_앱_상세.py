"""화면 1 → 화면 3 이동(문장 26)과 화면 3 상세(문장 28)를 AppTest로 확인한다. hospital_test만 쓴다."""
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from db import execute
from 앱.연결 import get_conn

ROOT = Path(__file__).resolve().parent.parent
PAGE1 = str(ROOT / "앱" / "pages" / "1_질환별_1등급_찾기.py")
PAGE3 = str(ROOT / "앱" / "pages" / "3_병원_상세.py")
PAGE5 = str(ROOT / "앱" / "pages" / "5_관심_병원.py")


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


def _texts(at):
    out = []
    for kind in (at.markdown, at.subheader, at.header, at.caption, at.text):
        out += [e.value for e in kind]
    return out


def test_page1_hospital_button_sets_selection_and_switches_to_page3(sample_db, monkeypatch):
    calls = []
    monkeypatch.setattr(st, "switch_page", lambda page, *a, **k: calls.append(page))
    at = AppTest.from_file(PAGE1).run(timeout=30)
    at.selectbox(key="항목").select("12")
    at.selectbox(key="시도").select("260000").run()
    at.selectbox(key="시군구").select("260001").run()
    assert any(b.key == "병원_U" for b in at.button)           # 목록에 병원 이름 버튼이 있다
    at.button(key="병원_U").click().run(timeout=30)
    assert at.session_state["선택병원키"] == "U"               # 누른 병원이 선택된다
    assert len(calls) == 1 and "3_병원_상세" in str(calls[0])   # 화면 3으로 이동을 요청했다


def test_page1_sorts_the_same_candidates_by_quality(sample_db):
    at = AppTest.from_file(PAGE1).run(timeout=30)
    at.selectbox(key="항목").select("12")
    at.selectbox(key="시도").select("260000").run()
    at.selectbox(key="시군구").select("260001").run()
    keys = lambda: [button.key for button in at.button if button.key and button.key.startswith("병원_")]
    assert keys() == ["병원_U", "병원_P", "병원_A"]
    at.radio[0].set_value("품질 점수 높은 순").run()
    assert keys() == ["병원_U", "병원_A", "병원_P"]


def test_page5_updates_only_the_opened_memo(sample_db):
    execute(sample_db, """INSERT INTO 관심병원 (사용자번호, 병원키, 메모)
                         VALUES (1, 'U', '기존 메모'), (1, 'P', '다른 병원 메모')""")
    at = AppTest.from_file(PAGE5).run(timeout=30)
    editor = next(field for field in at.text_input if field.value == "기존 메모")
    index = list(at.text_input).index(editor)
    editor.input("  검진 '자료' 준비  ")
    saves = [button for button in at.button if button.label == "메모 저장"]
    saves[index].click().run(timeout=30)
    from 앱.질의 import list_favorites
    assert not at.exception
    assert {row["병원키"]: row["메모"] for row in list_favorites(sample_db, 1)} == {
        "U": "검진 '자료' 준비", "P": "다른 병원 메모",
    }


def test_page3_shows_phone_departments_equipment_nursing(sample_db):
    execute(sample_db, "UPDATE 병원 SET 전화번호 = '052-000-0000' WHERE 병원키 = 'U'")
    execute(sample_db, "INSERT INTO 장비 (장비코드, 장비명) VALUES ('X1', '시험장비')")
    execute(sample_db, "INSERT INTO 병원_장비 (병원키, 장비코드, 대수) VALUES ('U', 'X1', 3)")
    execute(sample_db, "INSERT INTO 간호등급유형 (유형코드, 유형명) VALUES ('T1', '시험유형')")
    execute(sample_db, "INSERT INTO 병원_간호등급 (병원키, 유형코드, 등급) VALUES ('U', 'T1', '2')")
    at = AppTest.from_file(PAGE3)
    at.session_state["선택병원키"] = "U"
    at.run(timeout=30)
    assert not at.exception
    assert any("052-000-0000" in t for t in _texts(at))                      # 전화번호
    frames = [d.value for d in at.dataframe]
    flat = [row for f in frames for row in f.to_dict("records")]
    assert {"진료과목": "외과", "전문의수": 2} in flat                       # 진료과목별 전문의수
    assert {"장비": "시험장비", "대수": 3} in flat                            # 장비와 대수
    assert {"유형": "시험유형", "등급": "2"} in flat                          # 간호등급
    assert any(r.get("평가항목") and r.get("등급") for r in flat)             # 평가 결과 행


def test_page3_registers_favorite_for_selected_user(sample_db):
    at = AppTest.from_file(PAGE3)
    at.session_state["선택병원키"] = "U"
    at.run(timeout=30)
    at.text_input(key="등록메모").input("시험 메모")
    at.button(key="등록").click().run(timeout=30)
    assert any("관심 병원에 등록했습니다" in m.value for m in at.success)
    rows = sample_db.cursor()
    rows.execute("SELECT 병원키, 메모 FROM 관심병원 WHERE 사용자번호 = 1")
    got = list(rows.fetchall())
    sample_db.commit()
    assert [(r["병원키"], r["메모"]) for r in got] == [("U", "시험 메모")]
