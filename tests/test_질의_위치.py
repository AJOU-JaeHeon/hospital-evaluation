"""Task 35: 내 위치(위도, 경도)로 가까운 시군구와 1등급 병원을 찾는 질의 시험."""
import math

import pytest

from 앱.질의 import find_top_hospitals, find_top_hospitals_near, list_sggu, nearest_sggu

# 소규모.sql의 병원 좌표: A(37.5796, 126.9990) 서울, U(35.5266, 129.4296) 울산, P(35.1000, 129.0300) 부산
SEA = (33.0, 125.0)  # 제주 서쪽 바다 한가운데. 가장 가까운 병원은 P(부산)이다.


def test_nearest_sggu_picks_closest_hospital(sample_db):
    r = nearest_sggu(sample_db, 35.5267, 129.4297)  # 병원 U 바로 옆
    assert r["시군구코드"] == "260001" and r["시도코드"] == "260000"
    assert r["시군구명"] == "동구" and r["시도명"]
    assert r["거리_km"] < 1


def test_nearest_sggu_far_point_returns_distance(sample_db):
    r = nearest_sggu(sample_db, *SEA)
    assert r["시군구코드"] == "210001"
    assert r["거리_km"] > 300


def test_nearest_sggu_returns_none_without_hospitals(schema_db):
    assert nearest_sggu(schema_db, 36.35, 127.38) is None


def test_near_sorts_by_distance_from_point(sample_db):
    from_seoul = [r["병원키"] for r in find_top_hospitals_near(sample_db, "12", 37.57, 126.98)]
    from_busan = [r["병원키"] for r in find_top_hospitals_near(sample_db, "12", 35.10, 129.03)]
    assert from_seoul == ["A", "U", "P"]
    assert from_busan == ["P", "U", "A"]


def test_near_distance_is_measured_from_the_point(sample_db):
    rows = find_top_hospitals_near(sample_db, "12", 35.5267, 129.4297)
    assert rows[0]["병원키"] == "U" and rows[0]["거리_km"] < 1
    assert set(rows[0]) == {"병원키", "병원명", "종별명", "주소", "거리_km", "축소점수",
                            "필요과목_충족", "필요과목_전체", "필요장비_충족", "필요장비_전체"}
    assert rows[0]["필요과목_충족"] == 1 and rows[0]["필요과목_전체"] == 1


def test_near_radius_filters(sample_db):
    assert find_top_hospitals_near(sample_db, "12", *SEA, 반경_km=1) == []
    rows = find_top_hospitals_near(sample_db, "12", 35.10, 129.03, 반경_km=100)
    assert [r["병원키"] for r in rows] == ["P", "U"]


def test_near_includes_asthma_yangho(sample_db):
    assert [r["병원키"] for r in find_top_hospitals_near(sample_db, "16", 35.10, 129.03)] == ["P"]


def test_near_limit(sample_db):
    assert len(find_top_hospitals_near(sample_db, "12", 37.57, 126.98, limit=2)) == 2


@pytest.mark.parametrize("반경", [None, 100])
def test_near_matches_sggu_based_when_point_is_centroid(sample_db, 반경):
    centroids = [(g["시군구코드"], g["대표위도"], g["대표경도"])
                 for sido in ("110000", "210000", "260000") for g in list_sggu(sample_db, sido)]
    assert len(centroids) == 3
    for code, lat, lon in centroids:
        a = find_top_hospitals(sample_db, "12", code, 반경_km=반경)
        b = find_top_hospitals_near(sample_db, "12", lat, lon, 반경_km=반경)
        assert [r["병원키"] for r in a] == [r["병원키"] for r in b]
        for x, y in zip(a, b):
            assert x["거리_km"] == pytest.approx(y["거리_km"], abs=1e-6)


@pytest.mark.parametrize("lat, lon", [("abc", 127.0), (36.0, "1; DROP TABLE 병원"),
                                      (float("nan"), 127.0), (36.0, float("inf"))])
def test_bad_coordinates_raise_value_error(sample_db, lat, lon):
    with pytest.raises(ValueError):
        nearest_sggu(sample_db, lat, lon)
    with pytest.raises(ValueError):
        find_top_hospitals_near(sample_db, "12", lat, lon)


def test_pole_point_radius_search(sample_db):
    assert find_top_hospitals_near(sample_db, "12", 90.0, 0.0, 반경_km=50) == []
    assert nearest_sggu(sample_db, -90.0, 180.0)["거리_km"] > 1000


def test_antimeridian_longitudes_are_equivalent(sample_db):
    assert nearest_sggu(sample_db, 35, -180) == nearest_sggu(sample_db, 35, 180)


@pytest.mark.parametrize("lat, lon, radius", [(35, -179.9, 10000), (-90, 179.9, 20000)])
def test_global_radius_crossing_dateline_or_pole(sample_db, lat, lon, radius):
    all_rows = find_top_hospitals_near(sample_db, "12", lat, lon)
    expected = [row for row in all_rows if row["거리_km"] <= radius][:2]
    assert len(expected) == 2
    assert find_top_hospitals_near(sample_db, "12", lat, lon, radius, limit=2) == expected


def _haversine_km(lat1, lon1, lat2, lon2):
    """SQL과 따로 구한 기대 거리(파이썬 하버사인, 지구 반지름 6371km)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def test_near_radius_boundary_matches_independent_distance(sample_db):
    # 병원 U(35.5266, 129.4296)에서 북동쪽으로 떨어진 점. 거리는 약 12km이고 경도 보정까지 걸린다.
    lat, lon = 35.6000, 129.5000
    d = _haversine_km(lat, lon, 35.5266, 129.4296)
    assert 10 < d < 15
    above = find_top_hospitals_near(sample_db, "12", lat, lon, 반경_km=d + 0.05)
    below = find_top_hospitals_near(sample_db, "12", lat, lon, 반경_km=d - 0.05)
    assert [r["병원키"] for r in above] == ["U"]
    assert above[0]["거리_km"] == pytest.approx(d, abs=0.02)
    assert below == []
