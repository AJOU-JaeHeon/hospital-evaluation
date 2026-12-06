"""Task 38: 웹 AI 설명 API. 가짜 LLM만 쓴다. 가짜를 넣지 않는 시험도 키를 비우고 .env 읽기를 막아 네트워크로 나가지 않는다."""
import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db import run_sql_file
from 앱.llm import Failure, LLMUnavailable
from 앱.설명 import UNAVAILABLE, ltc_evidence
from 적재.장기요양_적재 import load_ltc

FIX = Path(__file__).resolve().parent / "fixtures"
L1 = "11111000001"


@pytest.fixture
def web(sample_db):
    """(클라이언트, app). app.state.llm은 시험이 정하고 끝나면 지운다."""
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: sample_db
    yield TestClient(app), app
    app.dependency_overrides.clear()
    if hasattr(app.state, "llm"):
        del app.state.llm


@pytest.fixture
def ltc_web(web, sample_db, tmp_path):
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, FIX / "장기요양_소규모.xlsx", tmp_path)
    return web


def _fake(sentences):
    calls = []

    def llm(system, user, schema, thinking=False):
        calls.append((system, user))
        return {"문장": sentences}
    llm.calls = calls
    return llm


def test_comparison_uses_server_facts_and_validates_choices(web):
    client, app = web
    sent = []
    body = {"병원키": ["A", "B"], "항목코드": "12"}

    def llm(system, prompt, schema, **kwargs):
        sent.append(json.loads(prompt))
        return {"확인순서": ["평가", "교통"]}

    app.state.llm = llm
    assert client.post("/api/explain/comparison", json={**body, "lat": 37}).status_code == 422
    assert not sent
    response = client.post("/api/explain/comparison", json=body).json()
    assert response["ok"] and len(response["문장"]) == 2
    assert all(f"{row['병원']} {row['공개결과']}" in response["문장"][0] for row in sent[0]["공개결과"])
    assert set(sent[0]) == {"평가항목", "공개결과", "확인항목"}
    app.state.llm = lambda *args, **kwargs: {"확인순서": ["평가", "임의 순위 1위"]}
    rejected = client.post("/api/explain/comparison", json=body).json()
    assert not rejected["ok"] and rejected["문장"] == []


def _unavailable(*a, **k):
    raise LLMUnavailable("sk-SECRET https://api.example.com/v1 키 없음")


def test_explain_hospital_ok_with_fake_llm(web):
    client, app = web
    app.state.llm = _fake(["축소점수는 1.0이다.", "평가항목수는 10개다.", "품질 점수는 참고 지표다."])
    r = client.post("/api/explain/hospital", json={"병원키": "A"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and len(body["문장"]) == 3 and body["이유"] is None
    assert body["근거"]["병원명"] == "A" and body["걸린숫자"] == []
    assert len(app.state.llm.calls) == 1


def test_explain_ltc_ok_with_fake_llm(ltc_web, sample_db):
    client, app = ltc_web
    ev = ltc_evidence(sample_db, L1)
    app.state.llm = _fake([f"이 요양원은 {ev['시군구명']}에 있다.", f"입소 정원은 {ev['입소정원']}명이다.",
                           "빈자리는 기관에 문의해야 한다."])
    r = client.post("/api/explain/ltc", json={"기관코드": L1})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and len(body["문장"]) == 3 and body["근거"]["기관명"] == ev["기관명"]


def test_explain_rejects_invented_number(ltc_web):
    client, app = ltc_web
    app.state.llm = _fake(["가", "나", "이 병원은 전국 77위이다."])
    r = client.post("/api/explain/hospital", json={"병원키": "A"})
    assert r.status_code == 200
    assert r.json()["ok"] is False and r.json()["걸린숫자"] == ["77"] and r.json()["이유"] == "근거에 없는 숫자"
    app.state.llm = _fake(["가", "나", "이 요양원은 전국 777위이다."])
    r = client.post("/api/explain/ltc", json={"기관코드": L1})
    assert r.json()["ok"] is False and r.json()["걸린숫자"] == ["777"] and r.json()["이유"]


@pytest.mark.parametrize("path,body", [("/api/explain/hospital", {"병원키": "A"}),
                                       ("/api/explain/ltc", {"기관코드": L1})])
def test_explain_unavailable_is_503_without_leaking(ltc_web, path, body):
    client, app = ltc_web
    app.state.llm = _unavailable
    r = client.post(path, json=body)
    assert r.status_code == 503
    assert r.json() == {"안내": UNAVAILABLE}
    assert "SECRET" not in r.text and "api.example" not in r.text and "http" not in r.text


@pytest.mark.parametrize("path,body", [("/api/explain/hospital", {"병원키": "A"}),
                                       ("/api/explain/ltc", {"기관코드": L1})])
def test_known_provider_failure_shows_category(ltc_web, path, body):
    client, app = ltc_web

    def quota(*args, **kwargs):
        raise LLMUnavailable(Failure.QUOTA)

    app.state.llm = quota
    response = client.post(path, json=body)
    assert response.status_code == 503 and response.json() == {"안내": Failure.QUOTA.value}


def test_explain_unavailable_when_llm_raises_directly(web, monkeypatch):
    """설명 함수가 LLMUnavailable을 그대로 올려도 503이다."""
    client, app = web
    import 웹.api as api

    def boom(*a, **k):
        raise LLMUnavailable("sk-SECRET")
    monkeypatch.setattr(api, "explain_hospital", boom)
    r = client.post("/api/explain/hospital", json={"병원키": "A"})
    assert r.status_code == 503 and r.json() == {"안내": UNAVAILABLE}


def test_explain_default_llm_without_key_is_503_and_never_calls_network(web, monkeypatch):
    client, app = web
    assert not hasattr(app.state, "llm")
    r = client.post("/api/explain/hospital", json={"병원키": "A"})
    assert r.status_code == 503 and r.json() == {"안내": UNAVAILABLE}


def test_explain_unknown_key_message(ltc_web):
    client, app = ltc_web
    fake = _fake(["a", "b", "c"])
    app.state.llm = fake
    r = client.post("/api/explain/hospital", json={"병원키": "없는병원"})
    assert r.status_code == 200
    assert r.json()["ok"] is False and r.json()["이유"] == "품질 점수가 없는 병원입니다"
    r = client.post("/api/explain/ltc", json={"기관코드": "00000000000"})
    assert r.status_code == 200
    assert r.json()["ok"] is False and r.json()["이유"] == "입소시설(요양원)이 아닙니다"
    assert fake.calls == []                      # 근거가 없으면 LLM을 부르지 않는다


def test_explain_does_not_log_text(ltc_web, caplog):
    client, app = ltc_web
    caplog.set_level(logging.DEBUG)
    s1, s2, s3 = "축소점수는 1.0이다.", "평가항목수는 10개다.", "고유문장표식을 남기지 않는다."
    app.state.llm = _fake([s1, s2, s3])
    r = client.post("/api/explain/hospital", json={"병원키": "A"})
    assert r.json()["ok"] is True
    client.post("/api/explain/ltc", json={"기관코드": L1})
    for text in (s1, s2, s3, "병원키", L1):
        assert text not in caplog.text, text


@pytest.mark.parametrize("path,body", [
    ("/api/explain/hospital", {}), ("/api/explain/hospital", {"병원키": ""}),
    ("/api/explain/hospital", {"병원키": "x" * 101}), ("/api/explain/hospital", {"병원키": 5}),
    ("/api/explain/ltc", {}), ("/api/explain/ltc", {"기관코드": ""}),
    ("/api/explain/ltc", {"기관코드": "1" * 12}),
])
def test_explain_rejects_bad_body_without_echo(web, caplog, path, body):
    client, app = web
    fake = _fake(["a", "b", "c"])
    app.state.llm = fake
    caplog.set_level(logging.DEBUG)
    r = client.post(path, json=body)
    assert r.status_code == 422 and r.json()["ok"] is False
    assert "input" not in r.text and "x" * 101 not in r.text + caplog.text
    assert fake.calls == []


def test_explain_is_post_only(web):
    client, _ = web
    assert client.get("/api/explain/hospital", params={"병원키": "A"}).status_code == 405
