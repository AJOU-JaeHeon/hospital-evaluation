"""모델 결과 보여 주기(Task 19): 파이프라인 요약, R² 읽기, 화면 3 두 칸, 홈 흐름. hospital_test만 쓴다."""
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from 앱.연결 import get_conn
from 앱.질의 import model_pipeline_summary, read_size_r2

ROOT = Path(__file__).resolve().parent.parent
PAGE3 = str(ROOT / "앱" / "pages" / "3_병원_상세.py")
HOME = str(ROOT / "앱" / "app.py")
RIGHT_TITLE = "이 프로젝트가 만든 값"
RIGHT_NOTE = "원본에는 이 값이 없습니다. 등급표에서 계산했습니다"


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


def test_pipeline_summary_counts(sample_db):
    s = model_pipeline_summary(sample_db)
    # 소규모.sql: 종별 01·11 병원 A, B, U, P 중 등급 행이 있는 병원은 A, U, P(B는 평가 없음, S는 종별 21).
    # 모델 항목은 12 하나이고, 그 항목에 등급 행이 있는 칸은 A·U·P의 3칸(P의 16은 양호이고 모델 항목 아님).
    assert s["등급병원수"] == 3 and s["등급칸수"] == 3
    assert s["모델항목수"] == 1 and s["품질점수_병원수"] == 4 and s["숨은우수_병원수"] == 0


def test_read_size_r2(tmp_path):
    f = tmp_path / "규모분석.md"
    f.write_text("| 모델 | R² |\n|---|---:|\n| 선형회귀 | 0.5366 |\n| 랜덤 포레스트 | 0.7060 |\n", encoding="utf-8")
    assert read_size_r2(f) == 0.706
    f.write_text("| 선형회귀 | 0.5366 |\n", encoding="utf-8")
    assert read_size_r2(f) is None
    assert read_size_r2(tmp_path / "없음.md") is None


def test_page3_splits_original_and_model(sample_db):
    at = AppTest.from_file(PAGE3)
    at.session_state["선택병원키"] = "A"
    at.run(timeout=30)
    assert not at.exception
    texts = _texts(at)
    assert RIGHT_TITLE in texts and RIGHT_NOTE in texts
    at = AppTest.from_file(PAGE3)
    at.session_state["선택병원키"] = "S"
    at.run(timeout=30)
    assert not at.exception
    texts = _texts(at)
    assert RIGHT_TITLE not in texts and RIGHT_NOTE not in texts


def test_home_shows_pipeline(sample_db, monkeypatch):
    monkeypatch.setattr("앱.질의.read_size_r2", lambda *a, **k: None)
    at = AppTest.from_file(HOME).run(timeout=60)
    assert not at.exception
    assert any("원본에 없는 정보" in e.value for e in at.subheader)
    r2 = [m for m in at.metric if "R²" in m.label]
    assert len(r2) == 1 and r2[0].value == "없음"
