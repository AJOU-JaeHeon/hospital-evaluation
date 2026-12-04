"""Task 36: 웹 API 읽기 경로. 응답은 질의 함수가 돌려주는 값을 JSON으로 바꾼 것과 같다."""
import json
from pathlib import Path

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient

from db import execute, run_sql_file
from 앱 import 질의
from 앱.문구 import NO_LTC, UNKNOWN_CODE, UNKNOWN_MATCH
from 적재.장기요양_적재 import load_ltc

FIX = Path(__file__).resolve().parent / "fixtures"
L1 = "11111000001"


def _as_json(value):
    return json.loads(json.dumps(jsonable_encoder(value)))


@pytest.fixture
def client(sample_db):
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: sample_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def ltc_client(sample_db, tmp_path):
    """장기요양 fixture를 올린 연결 위의 클라이언트."""
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, FIX / "장기요양_소규모.xlsx", tmp_path)
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: sample_db
    yield TestClient(app), sample_db
    app.dependency_overrides.clear()


def test_items_sido_sggu_lists(client, sample_db):
    r = client.get("/api/items")
    assert r.status_code == 200 and r.json() == _as_json(질의.list_items(sample_db)) and r.json()
    r = client.get("/api/sido")
    assert r.status_code == 200 and r.json() == _as_json(질의.list_sido(sample_db)) and r.json()
    r = client.get("/api/sido/110000/sggu")
    assert r.status_code == 200 and r.json() == _as_json(질의.list_sggu(sample_db, "110000"))
    assert [x["시군구코드"] for x in r.json()] == ["110001"]
    assert client.get("/api/sido/999999/sggu").json() == []


def test_hospitals_matches_query_function(client, sample_db):
    want = _as_json(질의.find_top_hospitals(sample_db, "12", "260001"))
    assert want                                   # 시험 자료에 1등급 병원이 있다
    r = client.get("/api/sggu/260001/hospitals", params={"item": "12"})
    assert r.status_code == 200 and r.json() == want
    want_r = _as_json(질의.find_top_hospitals(sample_db, "12", "260001", 10.0))
    r = client.get("/api/sggu/260001/hospitals", params={"item": "12", "radius": "10"})
    assert r.status_code == 200 and r.json() == want_r


def test_hospitals_empty_returns_empty_list(client):
    r = client.get("/api/sggu/110001/hospitals", params={"item": "99"})   # 1등급 병원이 없는 항목
    assert r.status_code == 200 and r.json() == []
    r = client.get("/api/sggu/110001/hospitals", params={"item": "12", "radius": "0.001"})   # 반경 안에 병원이 없다
    assert r.status_code == 200 and r.json() == []


@pytest.mark.parametrize("radius", ["abc", "-1", "0", "nan", "inf", "-inf", ""])
def test_hospitals_bad_radius_is_422(client, radius):
    r = client.get("/api/sggu/260001/hospitals", params={"item": "12", "radius": radius})
    assert r.status_code == 422


def test_hospitals_requires_item(client):
    assert client.get("/api/sggu/260001/hospitals").status_code == 422


def test_hospital_detail_ok_and_404(client, sample_db):
    execute(sample_db, "UPDATE 병원 SET 개설일 = %s WHERE 병원키 = %s", ("1994-04-25", "A"))
    r = client.get("/api/hospitals/A")
    assert r.status_code == 200
    assert r.json() == _as_json(질의.hospital_detail(sample_db, "A"))
    assert r.json()["기본"]["병원키"] == "A"
    assert r.json()["기본"]["개설일"] == "1994-04-25"
    assert client.get("/api/hospitals/B").json()["기본"]["개설일"] is None
    r = client.get("/api/hospitals/없는병원")
    assert r.status_code == 404


def test_ltc_returns_both_lists_and_supply(ltc_client):
    client, conn = ltc_client
    r = client.get("/api/sggu/110001/ltc")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"요양원", "요양병원", "공급", "공급중앙값", "안내"}
    assert body["요양원"] == _as_json(질의.ltc_in_sggu(conn, "110001"))
    assert body["요양병원"] == _as_json(질의.ltc_hospitals_in_sggu(conn, "110001"))
    assert body["공급"] == _as_json(질의.ltc_supply(conn, "110001"))
    med, n = 질의.ltc_supply_median(conn)
    assert body["공급중앙값"] == {"값": med, "시군구수": n}
    assert [x["기관코드"] for x in body["요양원"]] == [L1, "11111000002", "11111000003"]
    assert [x["병원명"] for x in body["요양병원"]] == ["R"]
    assert all("기관코드" in x for x in body["요양원"]) and all("병원명" in x for x in body["요양병원"])
    assert body["안내"] is None
    # 화면 8이 쓰는 값: 이전 주기 표시, 수시평가, 이력, 인력 비율
    old = client.get("/api/sggu/260001/ltc").json()["요양원"][0]
    assert old["이전주기"] is True and old["수시연도"] == 2023 and old["수시등급"] == "B"
    assert {"이력", "연속A", "변화", "요양보호사당정원", "간호인력당정원", "입소정원"} <= set(old)


def test_ltc_no_facility_message_field(ltc_client):
    client, conn = ltc_client
    r = client.get("/api/sggu/210001/ltc")           # 부산 중구: 요양원 없음, 시군구 확인 누락도 없다
    assert r.status_code == 200
    body = r.json()
    assert body["요양원"] == [] and body["안내"] == NO_LTC


def test_ltc_unknown_match_and_unknown_code_notes(ltc_client):
    client, conn = ltc_client
    execute(conn, "INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명, 행정기관코드) VALUES ('110002','110000','시험구','1122000000')")
    body = client.get("/api/sggu/110002/ltc").json()          # 서울에는 시군구를 못 찾은 기관이 있다
    assert body["요양원"] == [] and body["안내"] == UNKNOWN_MATCH
    execute(conn, "INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명, 행정기관코드) VALUES ('260002','260000','코드없는구',NULL)")
    body = client.get("/api/sggu/260002/ltc").json()
    assert body["요양원"] == [] and body["안내"] == UNKNOWN_CODE


def test_ltc_unknown_sggu_404(ltc_client):
    client, _ = ltc_client
    assert client.get("/api/sggu/999999/ltc").status_code == 404


def test_ltc_notice_is_shared_with_streamlit_page():
    """안내를 정하는 규칙은 질의.ltc_unknown_note 하나다. 화면 8은 같은 함수를 부른다."""
    src = (Path(__file__).resolve().parent.parent / "앱" / "pages" / "8_부모님_모실_곳.py").read_text(encoding="utf-8")
    assert "ltc_unknown_note" in src and "UNKNOWN_MATCH if" not in src
