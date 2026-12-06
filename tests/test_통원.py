"""REST 응답을 테스트에 고정한다. 외부 카카오맵 요청은 보내지 않는다."""
from types import SimpleNamespace

import pytest
import requests
from fastapi.testclient import TestClient

from 앱.통원 import KakaoTransit
from 웹.main import app
from 웹.의존 import get_db


def kakao_reply(data=None, status=200):
    return SimpleNamespace(status_code=status, json=lambda: data)


def route(seconds, fare, *, vehicle=None):
    return {"properties": {"totalTime": seconds, "fare": fare, "transfers": 1},
            "steps": [{"properties": {"vehicles": [{"name": vehicle}]}}] if vehicle else []}


@pytest.fixture
def transit_client(sample_db, monkeypatch):
    calls = []
    responses = []

    def api_get(url, **kwargs):
        calls.append((url, kwargs))
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(app.state, "transit_provider", KakaoTransit("offline-test", api_get), raising=False)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: sample_db)
    return TestClient(app), calls, responses


def test_kakao_shortest_route_and_missing_fare():
    payload = {"status": "OK", "routes": [route(720, {"value": 1600}), route(540, None)]}
    api = KakaoTransit("offline-test", lambda *args, **kwargs: kakao_reply(payload))
    result = api.route((37.5, 127.0), (37.6, 127.0))
    assert result["시간_초"] == 540 and result["요금_원"] is None and result["환승"] == 1
    payload["routes"] = [route(3900, {"value": 2000}, vehicle="KTX-산천")]
    result = api.route((37.5, 127.0), (36.3, 127.0))
    assert result["철도요금확인"] is True and result["요금_원"] is None
    payload["routes"][0]["steps"] = [{"properties": {"guidance": "SRT 승차 (수서역 > 대전역)"}}]
    result = api.route((37.5, 127.0), (36.3, 127.0))
    assert result["철도요금확인"] is True and result["요금_원"] is None
    payload["routes"] = [route(720, {"value": 1600}, vehicle="간선 101")]
    payload["routes"][0]["steps"][0]["properties"].update(type="BUS", guidance="KTX 대전역 앞 정류장 방면")
    result = api.route((37.5, 127.0), (37.6, 127.0))
    assert result["철도요금확인"] is False and result["요금_원"] == 1600


def test_transit_looks_up_both_directions_without_leaking_request(transit_client):
    client, calls, responses = transit_client
    responses.extend([
        kakao_reply({"status": "OK", "routes": [route(600, {"value": 1700})]}),
        kakao_reply({"status": "OK", "routes": [route(900, {"value": 2300})]}),
        kakao_reply({"status": "OK", "routes": [route(1200, None)]}),
        kakao_reply({"status": "NO_RESULTS"}),
    ])
    origin = {"lat": 37.5111, "lon": 127.0123}
    result = client.post("/api/transit/compare", json={**origin, "병원키": ["A", "B"]})
    assert result.status_code == 200 and result.headers["Cache-Control"] == "no-store"
    assert "37.5111" not in result.text and "127.0123" not in result.text and "offline-test" not in result.text
    a, b = result.json()["경로"]
    assert a["병원키"] == "A" and b["병원키"] == "B"
    assert (a["가는길"]["시간_초"], a["오는길"]["시간_초"]) == (600, 900)
    assert (a["가는길"]["요금_원"], a["오는길"]["요금_원"]) == (1700, 2300)
    assert b["가는길"]["요금_원"] is None and b["오는길"]["상태"] == "경로 없음"
    assert len(calls) == 4
    for i, (url, options) in enumerate(calls):
        assert url == "https://dapi.kakao.com/v2/routing/publictraffic"
        assert set(options["params"]) == {"start_x", "start_y", "end_x", "end_y"}
        side = "end" if i % 2 else "start"
        assert options["params"][side + "_x"] == origin["lon"] and options["params"][side + "_y"] == origin["lat"]
        assert not options["allow_redirects"]


def test_transit_station_search_limits_public_origins(transit_client):
    client, calls, responses = transit_client
    responses.append(kakao_reply({"documents": [
        {"place_name": "서울역", "category_group_code": "SW8", "x": "126.9707", "y": "37.5547", "address_name": "서울 중구"},
        {"place_name": "서울역 정류장", "category_name": "교통,수송 > 버스정류장", "x": "126.971", "y": "37.555"},
        {"place_name": "다른 상점", "category_name": "상점", "x": "126.97", "y": "37.554"},
        {"place_name": "좌표 오류", "category_group_code": "SW8", "x": "nan", "y": "37.5"},
    ]}))
    ok = client.post("/api/transit/origins", json={"이름": "서울역"})
    assert ok.status_code == 200 and ok.headers["Cache-Control"] == "no-store"
    assert [r["이름"] for r in ok.json()["출발지"]] == ["서울역", "서울역 정류장"]
    invalid = client.post("/api/transit/origins", json={"이름": "집 주소 17"})
    assert invalid.status_code == 422 and "집 주소" not in invalid.text and len(calls) == 1


@pytest.mark.parametrize("http", [401, 403, 429])
def test_transit_does_not_retry_provider_auth_or_quota_errors(transit_client, http):
    client, calls, responses = transit_client
    responses.append(kakao_reply(status=http))
    result = client.post("/api/transit/compare", json={"lat": 37.5, "lon": 127.0, "병원키": ["A", "B"]})
    assert result.status_code == (429 if http == 429 else 503) and len(calls) == 1


def test_transit_timeout_preserves_other_direction(transit_client):
    client, _, responses = transit_client
    responses.extend([requests.ReadTimeout("private location"), kakao_reply({"status": "NO_RESULTS"}),
                      kakao_reply({"status": "NO_RESULTS"}), kakao_reply({"status": "NO_RESULTS"})])
    result = client.post("/api/transit/compare", json={"lat": 37.5, "lon": 127.0, "병원키": ["A", "B"]})
    assert result.status_code == 200 and "private location" not in result.text
    assert [result.json()["경로"][0][side]["상태"] for side in ("가는길", "오는길")] == ["조회 실패", "경로 없음"]


def test_transit_requires_public_hospital_keys(transit_client):
    client, calls, _ = transit_client
    base = {"lat": 37.5, "lon": 127.0}
    assert client.post("/api/transit/compare", json={**base, "병원키": ["A", "없음"]}).status_code == 404
    assert client.post("/api/transit/compare", json={**base, "병원키": ["A", "A"]}).status_code == 422
    assert client.post("/api/transit/compare", json={**base, "병원키": ["A", "B"], "질환": "example"}).status_code == 422
    assert not calls


def test_missing_transit_credentials_publish_availability_without_request(transit_client):
    client, calls, _ = transit_client
    app.state.transit_provider = KakaoTransit("")
    result = client.get("/api/transit/status")
    assert result.json() == {"설정됨": False} and result.headers["Cache-Control"] == "no-store"
    assert client.post("/api/transit/compare", json={"lat": 37.5, "lon": 127.0, "병원키": ["A", "B"]}).status_code == 503
    assert not calls
