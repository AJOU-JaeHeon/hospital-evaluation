"""Task 36: 웹 API 읽기 경로. 응답은 질의 함수가 돌려주는 값을 JSON으로 바꾼 것과 같다."""
import json
from pathlib import Path

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient

from db import execute, run_sql_file
from 앱 import 질의
from 앱.문구 import NO_LTC, UNKNOWN_CODE, UNKNOWN_MATCH
from 앱.첫진료 import FIRST_VISIT_GUIDES
from 앱.퇴원돌봄 import DAEJEON_REFERRAL
from 적재.장기요양_적재 import load_ltc

FIX = Path(__file__).resolve().parent / "fixtures"
L1 = "11111000001"


def _as_json(value):
    return json.loads(json.dumps(jsonable_encoder(value)))


def test_published_regional_context(client):
    response = client.get("/api/sggu/250004/care-contact").json()
    assert response["담당"]["관할"] == "대전 동구" and response["기준"] == "2026년 11월"
    assert response["출처"].startswith("https://www.mohw.go.kr/")
    assert client.get("/api/sggu/999999/care-contact").json()["담당"] is None
    ages = client.get("/api/outpatient-flow").json()["지역"]
    assert ages["대전"][-1] == {"연도": 2024, "전국": 329876, "서울": 110726, "비공개행": 0}
    assert ages["서울 외 전국"][-1]["전국"] == sum(
        values[-1]["전국"] for region, values in ages.items() if region not in {"서울", "서울 외 전국"}
    )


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


def test_hospital_matches_keeps_full_and_local_alternatives(client, sample_db):
    execute(sample_db, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES (%s,%s,%s,%s)",
            ("A", "16", "등급제외", None))
    result = client.post("/api/hospital-matches", json={"항목코드": ["12", "16"], "시군구코드": "110001"})
    assert result.status_code == 200 and result.headers["Cache-Control"] == "no-store"
    body = result.json()
    assert [item["항목코드"] for item in body["평가항목"]] == ["12", "16"]
    assert all(item["출처"].startswith("https://www.hira.or.kr/") for item in body["평가항목"])
    assert [row["병원키"] for row in body["후보"]] == ["P", "A", "S", "U"]
    p, a, s, _ = body["후보"]
    assert p["충족수"] == 2 and not p["선택지역"] and p["평가"]["16"]["결과구분"] == "양호"
    assert a["선택지역"] and [e["상태"] for e in a["평가"].values()] == ["조건 충족", "등급제외"]
    assert [e["상태"] for e in s["평가"].values()] == ["다른 등급", "자료 미확인"]
    assert p["평가"]["12"]["평가기간"] is None


def test_hospital_matches_distinguishes_official_scope_and_limits_loc(client, sample_db):
    execute(sample_db, """INSERT INTO 병원 (병원키, 병원명, 종별코드, 시군구코드, 위도, 경도, 위치)
        SELECT 'C', 'C', '31', 시군구코드, 위도, 경도, 위치 FROM 병원 WHERE 병원키 = 'P'""")
    execute(sample_db, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES ('C','24','등급',1)")
    result = client.post("/api/hospital-matches", json={"항목코드": ["12", "24"], "lat": 37.5735,
                                                       "lon": 126.979, "반경_km": 3})
    assert result.status_code == 200
    assert {row["병원키"] for row in result.json()["후보"]} == {"A", "S"}
    for row in result.json()["후보"]:
        assert row["평가"]["24"]["상태"] == "평가 대상 다름"
        assert row["평가"]["24"]["등급"] is None
    assert client.post("/api/hospital-matches", json={"항목코드": ["12", "24"],
                                                        "시군구코드": "999999"}).json()["후보"] == []


def test_hospital_matches_keeps_different_partial_candidates_under_limit(client, sample_db):
    for i in range(21):
        key = f"C{i}"
        execute(sample_db, """INSERT INTO 병원 (병원키, 병원명, 종별코드, 시군구코드, 위도, 경도, 위치)
            SELECT %s, %s, '31', 시군구코드, 위도, 경도, 위치 FROM 병원 WHERE 병원키 = 'P'""", (key, key))
        execute(sample_db, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES (%s,'24','등급',1)", (key,))
    response = client.post("/api/hospital-matches", json={"항목코드": ["12", "24"], "시군구코드": "210001"})
    assert response.status_code == 200
    rows = response.json()["후보"]
    assert len(rows) == 20 and rows[0]["병원키"] == "P"
    assert any(row["평가"]["24"]["상태"] == "평가 대상 다름" for row in rows)
    assert any(row["평가"]["24"]["상태"] == "조건 충족" for row in rows)


@pytest.mark.parametrize("body", [
    {"항목코드": ["12"], "시군구코드": "110001"},
    {"항목코드": ["12", "12"], "시군구코드": "110001"},
    {"항목코드": ["12", "99"], "시군구코드": "110001"},
    {"항목코드": ["12", "16"], "lat": 37.5735},
    {"항목코드": ["12", "16"], "lat": 37.5735, "lon": 126.979, "시군구코드": "110001"},
    {"항목코드": ["12", "16"], "lat": 91.123, "lon": 126.979},
])
def test_hospital_matches_rejects_invalid_conditions_without_reflecting_coordinates(client, body):
    response = client.post("/api/hospital-matches", json=body)
    assert response.status_code == 422 and "91.123" not in response.text and "37.5735" not in response.text


def test_hidden_hospitals_filter_preserves_model_and_official_assessment_scopes(client, sample_db):
    execute(sample_db, """UPDATE 병원품질점수
        SET 규모예측점수 = 0.5, 잔차 = 0.5, 숨은우수여부 = TRUE WHERE 병원키 = 'A'""")
    path = "/api/hidden-hospitals"
    assert [row["병원키"] for row in client.get(path).json()] == ["A"]
    overall = client.get(path, params={"item": "12"}).json()
    assert overall["공식상위수"] == 3 and overall["규모예측수"] == 1
    assert [row["병원키"] for row in overall["숨은후보"]] == ["A"]
    assert [row["병원키"] for row in overall["공식평가대안"]] == ["P", "U"]
    assert "잔차" not in overall["공식평가대안"][0]

    local = client.get(path, params={"item": "12", "sido": "210000"}).json()
    assert local["공식상위수"] == 1 and local["숨은후보"] == []
    assert [row["병원키"] for row in local["공식평가대안"]] == ["P"]
    asthma = client.get(path, params={"item": "16", "sido": "210000"}).json()
    assert asthma["공식상위수"] == 1
    assert asthma["공식평가대안"][0]["결과구분"] == "양호"
    assert client.get(path, params={"item": "00"}).status_code == 422
    assert client.get(path, params={"item": "12", "sido": "999999"}).status_code == 422


def test_hidden_hospitals_total_is_not_limited_by_preview(client, sample_db):
    for i in range(9):
        key = f"sample-{i}"
        execute(sample_db, """INSERT INTO 병원 (병원키, 병원명, 종별코드, 시군구코드, 위도, 경도, 위치)
            SELECT %s, %s, '11', 시군구코드, 위도, 경도, 위치 FROM 병원 WHERE 병원키 = 'A'""", (key, key))
        execute(sample_db, """INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급)
            VALUES (%s, '12', '등급', 1)""", (key,))
    result = client.get("/api/hidden-hospitals", params={"item": "12", "sido": "110000"}).json()
    assert result["공식상위수"] == 10
    assert len(result["공식평가대안"]) == 8
    assert result["숨은후보"] == []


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


def test_first_visit_guide_is_attached_only_to_matching_hospital(client, monkeypatch):
    guide = next(iter(FIRST_VISIT_GUIDES.values()))
    monkeypatch.setitem(FIRST_VISIT_GUIDES, "A", guide)
    first = client.get("/api/hospitals/A").json()["첫진료"]
    assert first == guide
    assert first["외래예약"]["주소"].startswith("https://")
    assert "첫진료" not in client.get("/api/hospitals/B").json()


def test_discharge_referral_requires_a_verified_hospital_key(client, monkeypatch):
    from 웹 import api
    monkeypatch.setattr(api, "DAEJEON_REFERRAL_HOSPITALS", frozenset({"A"}))
    assert client.get("/api/hospitals/A").json()["퇴원연계"] == DAEJEON_REFERRAL
    assert "퇴원연계" not in client.get("/api/hospitals/B").json()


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


def test_regional_care_compares_across_borders_and_preserves_missing_data(ltc_client):
    client, conn = ltc_client
    execute(conn, """INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES
                     ('A','01','등급',1), ('U','01','등급',1), ('P','01','등급',2)""")
    execute(conn, """INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명)
                     VALUES ('260002','260000','시험구')""")
    path = "/api/regional-care"
    assert client.get(path, params={"item": "10"}).status_code == 422
    assert client.get(path, params={"item": "bad"}).status_code == 422
    result = client.get(path, params={"item": "01"})
    assert result.status_code == 200
    rows = {r["시군구코드"]: r for r in result.json()["지역"]}
    assert rows["110001"]["가까운병원키"] == "A"
    assert rows["110001"]["입소정원"] is None and "확인하지 못한" in rows["110001"]["정원안내"]
    assert rows["110001"]["비교구간"] == "unknown"
    other = rows["210001"]
    assert other["가까운병원키"] == "U" and other["병원시도명"] == "울산"
    assert other["입소정원"] == 0 and other["고령천명당정원"] is None
    assert other["정원안내"] == "고령 인구 자료 미확인" and other["비교구간"] == "unknown"
    assert rows["260002"]["거리안내"] == "대표 지점 미확인" and rows["260002"]["거리_km"] is None
    assert rows["260002"]["정원안내"] == "시군구 연결 미확인"
    assert result.json()["거리기준"]["시군구수"] == 3
    assert result.json()["거리기준"]["값"] == pytest.approx(rows["260001"]["거리_km"])
    assert rows["260001"]["비교구간"] == "near-high"  # 거리·정원 동률은 이내·이상
    med, count = 질의.ltc_supply_median(conn)
    assert result.json()["정원기준"] == {"값": med, "시군구수": count}
    assert "대표위도" not in result.text and "대표경도" not in result.text

    execute(conn, """INSERT INTO 인구 (시군구코드, 통계연월, 총인구수, 세대수, 고령인구수)
                     VALUES ('210001','202609',90000,30000,5000)""")
    updated = client.get(path, params={"item": "01"}).json()
    other = next(r for r in updated["지역"] if r["시군구코드"] == "210001")
    assert other["비교구간"] == "far-low" and other["고령천명당정원"] == 0
    assert updated["정원기준"] == result.json()["정원기준"]  # 요양원 없는 구역은 기준 표본에서 제외
    empty_item = client.get(path, params={"item": "19"}).json()
    assert empty_item["거리기준"] == {"값": None, "시군구수": 0}
    assert all(r["비교구간"] == "unknown" and r["가까운병원키"] is None for r in empty_item["지역"])


def test_ltc_notice_is_shared_with_streamlit_page():
    """안내를 정하는 규칙은 질의.ltc_unknown_note 하나다. 화면 8은 같은 함수를 부른다."""
    src = (Path(__file__).resolve().parent.parent / "앱" / "pages" / "8_부모님_모실_곳.py").read_text(encoding="utf-8")
    assert "ltc_unknown_note" in src and "UNKNOWN_MATCH if" not in src
