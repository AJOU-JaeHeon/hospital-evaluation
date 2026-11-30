import pytest

from 앱.llm import LLMUnavailable
from 앱.설명 import EXPLAIN_SCHEMA, check_numbers, evidence, explain_hospital, extract_numbers


def test_extract_numbers():
    assert extract_numbers("잔차는 -0.5, 대장암 1등급, 3.08이다") == ["-0.5", "1", "3.08"]


def test_check_numbers_allows_rounded():
    assert check_numbers("축소점수는 3.08이다", {"축소점수": 3.0812}) == []


def test_check_numbers_allows_grade():
    assert check_numbers("대장암 1등급", {"등급": {"대장암": 1}}) == []


def test_check_numbers_rejects_unknown():
    assert check_numbers("잔차는 5.2이다", {"축소점수": 1.0}) == ["5.2"]
    assert check_numbers("전국 3위", {"축소점수": 1.0}) == ["3"]


def test_evidence_none_without_score(sample_db):
    assert evidence(sample_db, "S") is None


def test_evidence_has_keys(sample_db):
    ev = evidence(sample_db, "A")
    for k in ("병원명", "종별명", "시군구명", "등급", "축소점수", "원점수", "평가항목수", "규모예측점수",
              "잔차", "숨은우수여부", "올린항목", "내린항목"):
        assert k in ev
    assert ev["축소점수"] == pytest.approx(1.0)
    assert ev["올린항목"] and ev["올린항목"][0]["기여"] == pytest.approx(0.5)


def _fake(sentences):
    calls = []

    def llm(system, user, schema, thinking=False):
        calls.append((system, user, schema, thinking))
        return {"문장": sentences}
    llm.calls = calls
    return llm


def test_explain_rejects_invented_number(sample_db):
    r = explain_hospital(sample_db, "A", llm=_fake(["가", "나", "이 병원은 전국 77위이다."]))
    assert r["ok"] is False and r["걸린숫자"] == ["77"] and r["이유"] == "근거에 없는 숫자"


def test_explain_ok_with_fake_llm(sample_db):
    llm = _fake(["축소점수는 1.0이다.", "평가항목수는 10개다.", "품질 점수는 참고 지표다."])
    r = explain_hospital(sample_db, "A", llm=llm)
    assert r["ok"] is True and len(r["문장"]) == 3 and r["이유"] is None and r["근거"]["병원명"] == "A"
    assert llm.calls[0][3] is False
    assert "json" in llm.calls[0][0] and '{"문장": ["' in llm.calls[0][0]


def test_explain_unavailable(sample_db):
    def llm(*a, **k):
        raise LLMUnavailable("키 없음")
    r = explain_hospital(sample_db, "A", llm=llm)
    assert r["ok"] is False and r["이유"] == "LLM을 지금 쓸 수 없습니다"


def test_explain_no_score_hospital(sample_db):
    r = explain_hospital(sample_db, "S", llm=_fake(["a", "b", "c"]))
    assert r["ok"] is False


def test_prompt_has_no_user_data(sample_db):
    llm = _fake(["축소점수는 1.0이다.", "평가항목수는 10개다.", "참고 지표다."])
    explain_hospital(sample_db, "A", llm=llm)
    text = llm.calls[0][0] + llm.calls[0][1]
    assert "시연사용자" not in text and "관심병원" not in text


def test_schema_bounds():
    assert EXPLAIN_SCHEMA["properties"]["문장"]["minItems"] == 3
    assert EXPLAIN_SCHEMA["properties"]["문장"]["maxItems"] == 5


def test_page3_button_without_key_does_not_crash(sample_db, monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    from 앱.연결 import get_conn
    monkeypatch.setenv("DB_NAME", "hospital_test")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    st.cache_resource.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "앱" / "pages" / "3_병원_상세.py"))
    at.session_state["선택병원키"] = "A"
    at.run(timeout=30)
    at.button(key="설명버튼").click().run(timeout=30)
    assert not at.exception
    assert any("LLM을 지금 쓸 수 없습니다" in w.value for w in at.warning)
    try:
        get_conn().close()
    except Exception:
        pass
    st.cache_resource.clear()


def test_check_numbers_catches_glued_digits():
    ev = {"축소점수": 1.0}
    assert check_numbers("전국3위이다", ev) == ["3"]
    assert check_numbers("상위10%이다", ev) == ["10"]
    assert extract_numbers("축소점수3.08이고 -0.5다") == ["3.08", "-0.5"]


def test_page3_retry_after_failure_calls_llm_again(sample_db, monkeypatch):
    import streamlit as st
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from 앱.연결 import get_conn
    import 앱.설명 as mod
    monkeypatch.setenv("DB_NAME", "hospital_test")
    st.cache_resource.clear()
    seq = [LLMUnavailable("x"), {"문장": ["축소점수는 1.0이다.", "평가항목수는 10개다.", "참고 지표다."]}]
    calls = []

    def fake(system, user, schema, thinking=False):
        calls.append(1)
        r = seq[len(calls) - 1] if len(calls) <= len(seq) else seq[-1]
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(mod, "ask_json", fake)
    monkeypatch.setattr(mod.explain_hospital, "__defaults__", (fake,))
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "앱" / "pages" / "3_병원_상세.py"))
    at.session_state["선택병원키"] = "A"
    at.run(timeout=30)
    at.button(key="설명버튼").click().run(timeout=30)
    at.button(key="설명버튼").click().run(timeout=30)
    assert len(calls) == 2 and not at.exception
    at.button(key="설명버튼").click().run(timeout=30)
    assert len(calls) == 2  # 성공은 다시 부르지 않는다
    try:
        get_conn().close()
    except Exception:
        pass
    st.cache_resource.clear()
