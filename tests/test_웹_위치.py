"""Task 37: 위치 API(POST 본문)와 좌표 비저장. 좌표는 응답·로그·DB·주소창에 남지 않는다."""
import logging
import re
from pathlib import Path

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient

from 앱 import 질의

ROOT = Path(__file__).resolve().parent.parent
LAT, LON = 36.351234, 127.384567          # 소수 자릿수가 많아 문자열 검사가 의미 있다
NUMS = ("36.351234", "127.384567")


@pytest.fixture
def client(sample_db):
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: sample_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_near_returns_sorted_hospitals(client, sample_db):
    want = jsonable_encoder(질의.find_top_hospitals_near(sample_db, "12", 37.57, 126.98))
    r = client.post("/api/near", json={"항목코드": "12", "lat": 37.57, "lon": 126.98})
    assert r.status_code == 200 and r.json() == want
    assert [x["병원키"] for x in r.json()] == ["A", "U", "P"]
    dist = [x["거리_km"] for x in r.json()]
    assert dist == sorted(dist)
    r = client.post("/api/near", json={"항목코드": "12", "lat": 35.10, "lon": 129.03, "반경_km": 100})
    assert [x["병원키"] for x in r.json()] == ["P", "U"]
    r = client.post("/api/near", json={"항목코드": "12", "lat": 33.0, "lon": 125.0, "반경_km": None})
    assert r.status_code == 200 and len(r.json()) == 3 and r.json()[0]["거리_km"] > 300


def test_near_sggu_returns_distance(client, sample_db):
    r = client.post("/api/near-sggu", json={"lat": 35.5267, "lon": 129.4297})
    assert r.status_code == 200
    assert r.json() == jsonable_encoder(질의.nearest_sggu(sample_db, 35.5267, 129.4297))
    assert r.json()["시군구코드"] == "260001" and r.json()["거리_km"] < 1
    assert set(r.json()) == {"시군구코드", "시도코드", "시도명", "시군구명", "거리_km"}
    far = client.post("/api/near-sggu", json={"lat": 33.0, "lon": 125.0}).json()
    assert far["거리_km"] > 300                    # 먼 거리도 그대로 돌려준다(경고는 화면이 한다)


def test_near_reports_nearest_distance_even_without_matches(client, sample_db):
    point = {"lat": 33.0, "lon": 125.0}
    r = client.post("/api/near", json={**point, "항목코드": "12", "반경_km": 1})
    assert r.status_code == 200 and r.json() == []
    expected = 질의.nearest_sggu(sample_db, **point)["거리_km"]
    assert float(r.headers["X-Nearest-Hospital-Km"]) == pytest.approx(expected)
    assert r.headers["Cache-Control"] == "no-store"


def test_near_sggu_404_without_hospitals(schema_db):
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: schema_db
    try:
        r = TestClient(app).post("/api/near-sggu", json={"lat": LAT, "lon": LON})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 404
    assert not any(n in r.text for n in NUMS)


BAD = [
    {"항목코드": "12", "lat": "abc", "lon": 127.384567},
    {"항목코드": "12", "lat": 91.123456, "lon": 127.384567},
    {"항목코드": "12", "lat": -91.123456, "lon": 127.384567},
    {"항목코드": "12", "lat": 36.351234, "lon": -181.123456},
    {"항목코드": "12", "lat": 36.351234, "lon": 180.123456},
    {"항목코드": "12", "lon": 127.384567},
    {"항목코드": "12", "lat": 36.351234},
    {"항목코드": "12", "lat": None, "lon": 127.384567},
    {"항목코드": "12", "lat": 36.351234, "lon": 127.384567, "반경_km": -5.123456},
    {"항목코드": "12", "lat": 36.351234, "lon": 127.384567, "반경_km": 0},
    {"항목코드": "12", "lat": 36.351234, "lon": 127.384567, "반경_km": "큼"},
    {"lat": 36.351234, "lon": 127.384567},
]


@pytest.mark.parametrize("body", BAD)
def test_near_rejects_bad_coordinates(client, caplog, body):
    caplog.set_level(logging.DEBUG)
    r = client.post("/api/near", json=body)
    assert r.status_code == 422
    nums = {str(v) for v in body.values() if isinstance(v, float)} | {"91.123456", "181.123456"}
    for n in nums | set(NUMS) | {"abc"}:
        if any(str(v) == n or n in str(v) for v in body.values()):
            assert n not in r.text, n
            assert n not in caplog.text, n
    assert "input" not in r.text and "ctx" not in r.text
    assert r.json()["ok"] is False and r.json()["errors"]
    assert all(set(e) == {"loc", "message"} for e in r.json()["errors"])


def test_near_sggu_rejects_bad_coordinates(client, caplog):
    caplog.set_level(logging.DEBUG)
    for body in ({"lat": 91.123456, "lon": 127.384567}, {"lat": 36.351234, "lon": -181.123456},
                 {"lat": "x"}, {}):
        r = client.post("/api/near-sggu", json=body)
        assert r.status_code == 422
        assert "91.123456" not in r.text and "181.123456" not in r.text
    assert "91.123456" not in caplog.text and "181.123456" not in caplog.text


def test_non_finite_json_numbers_are_422(client):
    for raw in ('{"lat": NaN, "lon": 127.4}', '{"lat": Infinity, "lon": 127.4}'):
        r = client.post("/api/near-sggu", content=raw, headers={"content-type": "application/json"})
        assert r.status_code == 422


def test_malformed_json_is_422_without_echo(client, caplog):
    caplog.set_level(logging.DEBUG)
    r = client.post("/api/near-sggu", content='{"lat": 36.351234, "lon": ', headers={"content-type": "application/json"})
    assert r.status_code == 422
    assert "36.351234" not in r.text and "36.351234" not in caplog.text


def test_near_rejects_get_with_coordinates_in_query(client, monkeypatch):
    calls = []
    monkeypatch.setattr(질의, "find_top_hospitals_near", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(질의, "nearest_sggu", lambda *a, **k: calls.append(a))
    for path in ("/api/near", "/api/near-sggu"):
        r = client.get(path, params={"lat": "36.351234", "lon": "127.384567"})
        assert r.status_code in (404, 405)
        assert not any(n in r.text for n in NUMS)
    assert calls == []


def test_coordinates_not_logged(client, caplog):
    caplog.set_level(logging.DEBUG)
    assert client.post("/api/near", json={"항목코드": "12", "lat": LAT, "lon": LON, "반경_km": 123.456789}).status_code == 200
    assert client.post("/api/near-sggu", json={"lat": LAT, "lon": LON}).status_code == 200
    assert client.post("/api/near", json={"항목코드": "12", "lat": 91.123456, "lon": LON}).status_code == 422
    text = caplog.text + "\n".join(r.getMessage() for r in caplog.records)
    for n in (*NUMS, "123.456789", "91.123456", "36.351234".replace(".", ",")):
        assert n not in text


def test_existing_read_routes_422_has_no_input_echo(client):
    r = client.get("/api/sggu/260001/hospitals", params={"item": "12", "radius": "abc"})
    assert r.status_code == 422
    assert "abc" not in r.text and "input" not in r.text
    assert r.json()["errors"][0]["loc"][-1] == "radius"


def test_run_disables_access_log(monkeypatch):
    import uvicorn
    from 웹 import 실행
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: seen.update(args=a, kwargs=k))
    실행.main()
    assert seen["args"] == ("웹.main:app",)
    assert seen["kwargs"] == {"host": "127.0.0.1", "port": 8000, "access_log": False}


# 2026-12-02 DDL에 있는 좌표 열(병원과 시군구의 고정 위치). 사용자 좌표가 아니다.
COORD_ALLOWED = {
    ("시군구", "대표위도"),   # 시군구 대표 위치(병원 좌표의 평균)
    ("시군구", "대표경도"),
    ("병원", "위도"),         # 병원 소재지
    ("병원", "경도"),
    ("병원", "위치"),         # 병원 소재지 POINT(공간 질의용)
}


def _ddl_tables():
    """sql/01_DDL.sql의 CREATE TABLE에서 {표: {열}}을 만든다."""
    text = (ROOT / "sql" / "01_DDL.sql").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\)\s*ENGINE", text, re.S):
        cols = set()
        for line in m.group(2).splitlines():
            first = line.strip().split(" ")[0]
            if first and first.upper() not in ("PRIMARY", "UNIQUE", "CHECK", "INDEX", "KEY",
                                               "FOREIGN", "CONSTRAINT") and not first.startswith("--"):
                cols.add(first.strip(","))
        out[m.group(1)] = cols
    return out


def test_no_coordinate_columns_in_db(schema_db):
    expected = _ddl_tables()
    assert len(expected) >= 20
    with schema_db.cursor() as cur:
        cur.execute("SELECT t.TABLE_NAME AS t, c.COLUMN_NAME AS c FROM INFORMATION_SCHEMA.TABLES t "
                    "JOIN INFORMATION_SCHEMA.COLUMNS c ON c.TABLE_SCHEMA = t.TABLE_SCHEMA AND c.TABLE_NAME = t.TABLE_NAME "
                    "WHERE t.TABLE_SCHEMA = 'hospital_test' AND t.TABLE_TYPE = 'BASE TABLE'")
        rows = cur.fetchall()
    actual = {}
    for r in rows:
        actual.setdefault(r["t"], set()).add(r["c"])
    assert actual == expected
    # 좌표처럼 보이는 열은 아래 허용 목록뿐이다. 사용자 좌표 열이 새로 생기면 여기서 실패한다.
    found = {(t, c) for t, cols in actual.items() for c in cols
             if re.search(r"위도|경도|위치|좌표|lat|lon", c, re.I)}
    assert found == COORD_ALLOWED
