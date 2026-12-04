"""Task 44: 웹 목록 응답의 위도, 경도, 전화번호. 좌표는 병원 소재지이며 사용자 좌표가 아니다."""
import pytest

from db import execute
from 앱 import 질의
from test_앱_요양원 import run8
from test_웹_api import client, ltc_client  # noqa: F401  (fixture)

PHONE = "02-000-0000"          # 시험용 예시 번호
SPOT = {"A": (37.5796, 126.9990), "R": (37.5800, 126.9900)}   # fixture의 병원 소재지


def _check(rows, with_phone):
    assert rows
    by_key = {r["병원키"]: r for r in rows}
    for r in rows:
        assert type(r["위도"]) is float and type(r["경도"]) is float
        assert r["전화번호"] == (PHONE if r["병원키"] == with_phone else None)
    key = with_phone
    assert (by_key[key]["위도"], by_key[key]["경도"]) == SPOT[key]


def _set_phone(conn, key):
    execute(conn, "UPDATE 병원 SET 전화번호 = %s WHERE 병원키 = %s", (PHONE, key))


@pytest.mark.parametrize("scope", ["top", "all"])
def test_candidates_have_position_and_phone(client, sample_db, scope):  # noqa: F811
    _set_phone(sample_db, "A")
    r = client.get("/api/sggu/110001/hospitals", params={"item": "12", "scope": scope})
    assert r.status_code == 200
    _check(r.json(), "A")


def test_near_with_scope_has_position_and_phone(client, sample_db):  # noqa: F811
    _set_phone(sample_db, "A")
    r = client.post("/api/near", json={"lat": 37.57, "lon": 126.98, "항목코드": "12", "범위": "all"})
    assert r.status_code == 200
    _check(r.json(), "A")


def test_ltc_hospitals_have_position_and_phone(ltc_client):  # noqa: F811
    client, conn = ltc_client
    rows = client.get("/api/sggu/110001/ltc").json()["요양병원"]
    assert [r["병원키"] for r in rows] == ["R"]
    assert (rows[0]["위도"], rows[0]["경도"]) == SPOT["R"]
    assert type(rows[0]["위도"]) is float and type(rows[0]["경도"]) is float
    assert rows[0]["전화번호"] is None
    _set_phone(conn, "R")
    _check(client.get("/api/sggu/110001/ltc").json()["요양병원"], "R")


def test_row_order_unchanged(ltc_client):  # noqa: F811
    """열을 더하기 전 SQL(dc26b73)과 같은 병원키 순서."""
    _, conn = ltc_client
    keys = lambda rows: [r["병원키"] for r in rows]
    got = {
        "top": keys(질의.web_hospital_candidates(conn, "12", "top", None, district="110001")),
        "all": keys(질의.web_hospital_candidates(conn, "12", "all", None, district="110001")),
    }
    assert got == ORDER
    # 요양병원 목록: 등급, 병상 수 많은 순, 병원키
    execute(conn, "INSERT INTO 병원 (병원키, 병원명, 종별코드, 시군구코드, 총병상수, 위도, 경도, 위치) VALUES "
                  "('R2','R2','28','110001',100,37.5,127.0,ST_GeomFromText('POINT(37.5 127.0)',4326)),"
                  "('R0','R0','28','110001',50,37.6,127.0,ST_GeomFromText('POINT(37.6 127.0)',4326))")
    execute(conn, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES ('R2','10','등급',1),('R0','10','등급',2)")
    assert keys(질의.ltc_hospitals_in_sggu(conn, "110001")) == ["R2", "R", "R0"]


def test_streamlit_ltc_hospital_table_columns_unchanged(ltc_client):  # noqa: F811
    _, conn = ltc_client
    _set_phone(conn, "R")
    assert "위도" in 질의.ltc_hospitals_in_sggu(conn, "110001")[0]   # 질의 행에는 새 열이 있다
    at = run8()
    assert list(at.dataframe[1].value.columns) == ["등급", "기관명", "의사 수", "병상 수"]


ORDER = {"top": ["A", "U", "P"], "all": ["S", "A", "U", "P"]}
