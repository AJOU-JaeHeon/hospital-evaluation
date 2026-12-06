"""홈 질문 경로를 실제 읽기 전용 DB 연결과 대체 모델 응답으로 검증한다."""
import pytest
from fastapi.testclient import TestClient

from db import execute
from 앱.llm import Failure, LLMUnavailable
from 웹.main import app


@pytest.fixture
def client(sample_db, monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("structured", [False, True])
def test_question_returns_read_only_view_rows(client, monkeypatch, structured):
    def model(system, user, schema, thinking=False):
        assert "v_llm_병원(" in system
        assert user == "병원 수를 알려 줘"
        return {"sql": "SELECT COUNT(*) AS 병원수 FROM v_llm_병원", "설명": "이 문장은 보내지 않는다"}

    monkeypatch.setattr(app.state, "llm", model, raising=False)
    response = client.post("/api/ask", json={"질문": " 병원 수를 알려 줘 ", "검색조건": structured})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"ok": True, "rows": [{"병원수": 5}], "잘림": False}


@pytest.mark.parametrize(("district", "expected"), [("종로구", "110001"), ("없는구", "")])
def test_home_search_validates_conditions(client, monkeypatch, district, expected):
    def model(system, user, schema, thinking=False):
        assert "12 대장암" in system and "search" in schema["properties"]
        return {"sql": "", "설명": "", "search": {"item": "12", "sido": "서울특별시",
                "sggu": district, "origin": "region", "scope": "all", "sort": "grade", "radius": "5.5"}}

    monkeypatch.setattr(app.state, "llm", model, raising=False)
    response = client.post("/api/ask", json={"질문": "종로 근처 대장암 평가순", "검색조건": True})
    assert response.status_code == 200
    result = response.json()["검색조건"]
    assert result == {"item": "12", "itemName": "대장암", "sido": "110000", "sidoName": "서울",
                      "sggu": expected, "sgguName": "종로구" if expected else "", "origin": "region",
                      "scope": "all", "sort": "grade", "radius": 5.5}


def test_question_returns_only_candidate_ids_for_colorectal_disclosure(client, monkeypatch):
    def model(system, user, schema, thinking=False):
        assert "세부 지표를 SQL로 계산하거나 다른 등급을 대신 반환하지 않는다" in system
        return {"sql": "SELECT 병원키, 병원명, 1 AS 예시값 FROM v_llm_병원 WHERE 병원키 = 'A'",
                "설명": "시험용 후보를 찾습니다"}

    monkeypatch.setattr(app.state, "llm", model, raising=False)
    result = client.post("/api/ask", json={"질문": "A 병원 대장암 30일 재입원율", "검색조건": True})
    assert result.json() == {"ok": True, "rows": [{"병원키": "A", "병원명": "A"}], "잘림": False, "공시항목": "12"}
    other = client.post("/api/ask", json={"질문": "A 병원 위암 평가", "검색조건": True})
    assert "공시항목" not in other.json() and other.json()["rows"][0]["예시값"] == 1


def test_web_find_candidates_return_official_grade_and_hidden_evidence(client, sample_db):
    execute(sample_db, "UPDATE 병원품질점수 SET 규모예측점수 = 0.2, 잔차 = 0.8, 숨은우수여부 = TRUE WHERE 병원키 = 'A'")
    path = "/api/sggu/110001/hospitals"
    all_grades = client.get(path, params={"item": "12", "scope": "all", "radius": 10}).json()
    top = client.get(path, params={"item": "12", "scope": "top", "radius": 10}).json()
    assert [(r["병원키"], r["등급"]) for r in all_grades] == [("S", 3), ("A", 1)]
    assert [r["병원키"] for r in top] == ["A"] and top[0]["숨은우수여부"]
    hidden = client.get("/api/hidden-hospitals").json()
    assert [(r["병원키"], r["잔차"], r["평가항목수"]) for r in hidden] == [("A", 0.8, 10)]
    near = client.post("/api/near", json={"항목코드": "12", "범위": "all", "반경_km": 10,
                                        "lat": 37.5735, "lon": 126.9790}).json()
    assert [(r["병원키"], r["등급"]) for r in near] == [("S", 3), ("A", 1)]


def test_question_rejects_queries_outside_allowed_views(client, monkeypatch):
    def model(*args, **kwargs):
        return {"sql": "SELECT * FROM 사용자", "설명": "이 문장은 보내지 않는다"}

    monkeypatch.setattr(app.state, "llm", model, raising=False)
    response = client.post("/api/ask", json={"질문": "검색 요청"})
    assert response.status_code == 200 and response.json()["ok"] is False
    assert "안전하게 조회할 수 없는" in response.json()["안내"]
    assert "SELECT" not in response.text and "사용자" not in response.text


def test_question_handles_model_outage_and_invalid_input(client, monkeypatch):
    def model(*args, **kwargs):
        raise LLMUnavailable(Failure.CONNECTION)

    monkeypatch.setattr(app.state, "llm", model, raising=False)
    bad = "비공개표식" * 70
    for question in ("  ", bad):
        response = client.post("/api/ask", json={"질문": question})
        assert response.status_code == 422 and "비공개표식" not in response.text
    response = client.post("/api/ask", json={"질문": "병원 수를 알려 줘"})
    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"안내": Failure.CONNECTION.value}
