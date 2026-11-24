from 앱.질의 import *

def test_distance_seoul_busan(sample_db):
    assert 320 <= distance_km(sample_db, 37.5663, 126.9779, 35.1798, 129.0750) <= 330

def test_list_sido_has_all_17(sample_db):
    assert len(list_sido(sample_db)) == 17

def test_list_sggu_filters_by_sido_and_returns_float(sample_db):
    rows = list_sggu(sample_db, "110000")
    assert [r["시군구코드"] for r in rows] == ["110001"] and isinstance(rows[0]["대표위도"], float)

def test_find_top_orders_by_distance_and_filters_grade(sample_db):
    rows = find_top_hospitals(sample_db, "12", "260001")
    assert [r["병원키"] for r in rows] == ["U", "P", "A"]
    assert rows[0]["필요과목_충족"] == 1 and rows[0]["필요과목_전체"] == 1

def test_find_top_includes_asthma_yangho(sample_db):
    assert [r["병원키"] for r in find_top_hospitals(sample_db, "16", "210001")] == ["P"]

def test_find_top_radius_excludes_far(sample_db):
    assert [r["병원키"] for r in find_top_hospitals(sample_db, "12", "260001", 반경_km=100)] == ["U", "P"]

def test_near_big5_level_ulsan(sample_db):
    rows = near_big5_level(sample_db, "260001")
    assert rows[0]["병원키"] == "U" and rows[0]["절약_km"] > 250
    assert "P" not in [r["병원키"] for r in rows]

def test_near_big5_level_saving_never_negative(sample_db):
    rows = near_big5_level(sample_db, "110001")
    assert rows and all(r["절약_km"] >= 0 for r in rows)

def test_pareto_front():
    assert pareto_front([(1, 0.5), (2, 1.0), (3, 0.8), (0.5, 0.1)]) == [True, True, False, True]

def test_hospital_detail_without_quality(sample_db):
    d = hospital_detail(sample_db, "S")
    assert d["품질"] is None and d["기여항목"] == [] and d["평가"][0]["등급"] == 3

def test_add_favorite_duplicate_returns_false(sample_db):
    assert add_favorite(sample_db, 1, "U", None) is True
    assert add_favorite(sample_db, 1, "U", None) is False
    assert len(list_favorites(sample_db, 1)) == 1

def test_memo_with_quote_saved(sample_db):
    add_favorite(sample_db, 1, "P", "엄마 '정기검진'; 3월")
    assert list_favorites(sample_db, 1)[0]["메모"] == "엄마 '정기검진'; 3월"
