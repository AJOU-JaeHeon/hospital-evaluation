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
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")  # 앱.llm이 load_dotenv를 이미 묶었으므로 dotenv를 바꿔도 소용없다
    monkeypatch.setattr("앱.llm.load_dotenv", lambda *a, **k: False)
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


# ===== Task 30: 요양원 설명 =====
import json as _json  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

from db import run_sql_file as _run_sql_file  # noqa: E402
from 적재.장기요양_적재 import load_ltc  # noqa: E402
from 앱.설명 import GRADE_MIX, explain_ltc, ltc_evidence  # noqa: E402

_FIX = _Path(__file__).resolve().parent / "fixtures"
L1, L3 = "11111000001", "11111000003"


@pytest.fixture
def ltc(sample_db, tmp_path):
    _run_sql_file(sample_db, _FIX / "장기요양_소규모.sql")
    for 판, rows in _json.loads((_FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(_json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, _FIX / "장기요양_소규모.xlsx", tmp_path)
    return sample_db


def test_ltc_evidence_has_keys(ltc):
    ev = ltc_evidence(ltc, L1)
    for k in ("기관명", "시도명", "시군구명", "입소정원", "요양보호사당정원", "간호인력당정원",
              "요양원등급(A~E, 건보공단)", "평가연도", "이전주기", "등급이력", "연속A", "시군구"):
        assert k in ev
    assert ev["요양원등급(A~E, 건보공단)"] in list("ABCDE")
    assert ev["시군구"]["입소시설수"] == 3
    assert ltc_evidence(ltc, "00000000000") is None
    assert ltc_evidence(ltc, L3)["요양원등급(A~E, 건보공단)"] is None   # 평가 없음


def test_explain_ltc_ok_with_fake_llm(ltc):
    ev = ltc_evidence(ltc, L1)
    llm = _fake([f"이 요양원은 {ev['시군구명']}에 있다.", f"입소 정원은 {ev['입소정원']}명이다.",
                 "빈자리는 기관에 문의해야 한다."])
    r = explain_ltc(ltc, L1, llm=llm)
    assert r["ok"] is True and len(r["문장"]) == 3 and r["이유"] is None
    system, user, _, thinking = llm.calls[0]
    assert thinking is False and "json" in system
    assert "A~E" in system and "요양병원 등급(1~5, 심평원)" in system and "요양병원 등급과 섞지 않는다" in system
    assert "시연사용자" not in system + user and "관심" not in system + user


def test_explain_ltc_rejects_invented_number(ltc):
    r = explain_ltc(ltc, L1, llm=_fake(["가", "나", "이 요양원은 전국 777위이다."]))
    assert r["ok"] is False and r["걸린숫자"] == ["777"] and r["이유"] == "근거에 없는 숫자"


def test_explain_ltc_rejects_mixed_grades(ltc):
    r = explain_ltc(ltc, L1, llm=_fake(["가", "나", "이 요양원은 1등급이다."]))
    assert r["ok"] is False and r["이유"] == GRADE_MIX


def test_explain_ltc_unavailable_and_not_home(ltc):
    def llm(*a, **k):
        raise LLMUnavailable("키 없음")
    assert explain_ltc(ltc, L1, llm=llm)["이유"] == "LLM을 지금 쓸 수 없습니다"
    assert explain_ltc(ltc, "00000000000", llm=_fake(["a", "b", "c"]))["ok"] is False


def test_page8_explain_button_without_key_does_not_crash(ltc, monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from 앱.연결 import get_conn
    monkeypatch.setenv("DB_NAME", "hospital_test")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")  # 앱.llm이 load_dotenv를 이미 묶었으므로 dotenv를 바꿔도 소용없다
    monkeypatch.setattr("앱.llm.load_dotenv", lambda *a, **k: False)
    st.cache_resource.clear()
    at = AppTest.from_file(str(_Path(__file__).resolve().parent.parent / "앱" / "pages" / "8_부모님_모실_곳.py")).run(timeout=60)
    at.selectbox(key="시도").select("110000").run(timeout=60)
    at.selectbox(key="시군구").select("110001").run(timeout=60)
    at.button(key="요양설명버튼").click().run(timeout=60)
    assert not at.exception
    assert any("LLM을 지금 쓸 수 없습니다" in w.value for w in at.warning)
    try:
        get_conn().close()
    except Exception:
        pass
    st.cache_resource.clear()


def test_page3_explanation_tilde_is_escaped(sample_db, monkeypatch):
    import streamlit as st
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from 앱.연결 import get_conn
    import 앱.설명 as mod
    monkeypatch.setenv("DB_NAME", "hospital_test")
    st.cache_resource.clear()
    fake = lambda system, user, schema, thinking=False: {"문장": ["축소점수는 1.0이다.", "평가항목수는 10개(~다)이다.", "참고 지표(~이다)다."]}
    monkeypatch.setattr(mod, "ask_json", fake)
    monkeypatch.setattr(mod.explain_hospital, "__defaults__", (fake,))
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "앱" / "pages" / "3_병원_상세.py"))
    at.session_state["선택병원키"] = "A"
    at.run(timeout=30)
    at.button(key="설명버튼").click().run(timeout=30)
    assert not at.exception
    texts = [m.value for m in at.markdown]
    assert any("(\\~다)" in x for x in texts) and not any("(~다)" in x for x in texts)
    try:
        get_conn().close()
    except Exception:
        pass
    st.cache_resource.clear()
