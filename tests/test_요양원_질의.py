import json
from pathlib import Path

import pytest

from db import execute, query, run_sql_file
from 앱.질의 import (add_ltc_favorite, list_ltc_favorites, ltc_hospitals_in_sggu, ltc_in_sggu, ltc_supply,
                     ltc_supply_ranking, remove_ltc_favorite)
from 적재.장기요양_적재 import load_ltc

FIX = Path(__file__).resolve().parent / "fixtures"
XLSX = FIX / "장기요양_소규모.xlsx"
L1, L2, L3, L4, L5, L6 = ("11111000001", "11111000002", "11111000003", "13117000001", "31111000009", "11111000010")


@pytest.fixture
def ltc(sample_db, tmp_path):
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, XLSX, tmp_path)
    return sample_db


def _one(conn, view, code):
    return query(conn, f"SELECT * FROM {view} WHERE 기관코드=%s", (code,))[0]


def test_current_grade_ignores_home_care(ltc):
    r = _one(ltc, "v_요양원_현재등급", L2)
    assert (r["평가연도"], r["등급"]) == (2025, "B")      # 2024 방문요양 A는 쓰지 않는다
    assert r["급여종류"].startswith("03")


def test_current_grade_old_cycle_and_sisi(ltc):
    r = _one(ltc, "v_요양원_현재등급", L4)
    assert (r["평가연도"], r["등급"]) == (2021, "C")
    assert bool(r["이전주기"]) is True
    assert (r["수시연도"], r["수시등급"]) == (2023, "B")
    r1 = _one(ltc, "v_요양원_현재등급", L1)
    assert bool(r1["이전주기"]) is False and r1["수시연도"] is None


def test_grade_history(ltc):
    r1 = _one(ltc, "v_요양원_등급이력", L1)
    assert (r1["이력"], r1["연속A"], r1["변화"]) == ("2021 A · 2025 A", 2, "같음")
    r2 = _one(ltc, "v_요양원_등급이력", L2)
    assert (r2["이력"], r2["연속A"], r2["변화"]) == ("2021 A · 2025 B", 0, "하락")
    r4 = _one(ltc, "v_요양원_등급이력", L4)
    assert (r4["이력"], r4["연속A"], r4["변화"]) == ("2021 C", 0, None)   # 수시평가는 이력에 넣지 않는다


def test_staff_ratio_null_when_zero(ltc):
    r1 = _one(ltc, "v_요양원_인력비율", L1)
    assert r1["입소정원"] == 40 and r1["요양보호사당정원"] == pytest.approx(2.0)   # 치매전담실 12 제외 → 40/20
    assert r1["간호인력당정원"] == pytest.approx(20.0)                              # 40/(1+1)
    r2 = _one(ltc, "v_요양원_인력비율", L2)
    assert r2["요양보호사당정원"] == pytest.approx(3.0) and r2["간호인력당정원"] is None   # 간호 0명 → NULL
    assert query(ltc, "SELECT 1 FROM v_요양원_인력비율 WHERE 기관코드=%s", (L5,)) == []   # 재가는 없다


def test_staff_ratio_null_when_capacity_zero(ltc):
    # 정원 0(치매전담실 정원만 있는 기관과 같은 꼴): 요양보호사가 있어도 비율은 0.0이 아니라 NULL
    execute(ltc, "UPDATE 요양기관_정원 SET 정원=0 WHERE 기관코드=%s AND 유형코드='A03'", (L1,))
    r1 = _one(ltc, "v_요양원_인력비율", L1)
    assert r1["입소정원"] == 0 and r1["요양보호사당정원"] is None and r1["간호인력당정원"] is None
    assert _one(ltc, "v_요양원_인력비율", L3)["요양보호사당정원"] == pytest.approx(3.0)   # 다른 기관은 그대로


def test_supply_uses_2025_only(ltc):
    s = ltc_supply(ltc, "110001")
    assert s["입소시설수"] == 3 and s["입소정원"] == 79
    assert s["평가정원_2025"] == 49 and s["A정원_2025"] == 40
    assert s["A정원비율"] == pytest.approx(40 / 49, abs=1e-4)
    assert s["평가없음정원비율"] == pytest.approx(30 / 79, abs=1e-4)
    assert s["고령천명당정원"] == pytest.approx(79 / 30, abs=1e-3)
    assert s["총인구천명당정원"] == pytest.approx(79 / 150, abs=1e-3)
    assert s["요양병원1등급수"] == 1 and s["대응누락"] is True
    t = ltc_supply(ltc, "260001")
    assert t["A정원비율"] is None and t["입소정원"] == 50 and t["평가없음정원비율"] == 0   # 2021년 평가는 2025 비율에 안 들어간다
    assert t["대응누락"] is False
    assert ltc_supply(ltc, "999999") is None


def test_supply_null_when_no_elderly_population(ltc):
    execute(ltc, "UPDATE 인구 SET 고령인구수=NULL")
    s = ltc_supply(ltc, "260001")
    assert s["고령천명당정원"] is None and s["총인구천명당정원"] == pytest.approx(50 / 80, abs=1e-3)
    assert ltc_supply_ranking(ltc) == []


def test_ranking_excludes_unmatched_sido(ltc):
    assert ltc_supply(ltc, "110001")["대응누락"] is True       # L6: 서울, 시군구 NULL
    rank = ltc_supply_ranking(ltc)
    assert [r["시군구코드"] for r in rank] == ["260001"]        # 110001 대응누락, 210001은 고령 인구 NULL
    assert rank[0]["고령천명당정원"] == pytest.approx(5.0)
    assert ltc_supply_ranking(ltc, 0) == []


def test_ltc_in_sggu_order(ltc):
    rows = ltc_in_sggu(ltc, "110001")
    assert [r["기관코드"] for r in rows] == [L1, L2, L3]        # L5(재가)와 L6(시군구 없음)은 없다
    assert [r["등급"] for r in rows] == ["A", "B", None]
    assert rows[0]["이력"] == "2021 A · 2025 A" and rows[0]["이전주기"] is False
    assert rows[2]["평가연도"] is None and rows[2]["이력"] is None
    assert rows[1]["간호인력당정원"] is None
    old = ltc_in_sggu(ltc, "260001")[0]
    assert old["이전주기"] is True and (old["수시연도"], old["수시등급"]) == (2023, "B")


def test_ltc_hospitals_in_sggu(ltc):
    rows = ltc_hospitals_in_sggu(ltc, "110001")
    assert [r["병원명"] for r in rows] == ["R"] and rows[0]["등급"] == 1
    assert {"의사수", "병상수"} <= set(rows[0])
    assert ltc_hospitals_in_sggu(ltc, "260001") == []           # 종별 28이 아닌 병원은 나오지 않는다


def test_ltc_favorite_rules(ltc):
    assert add_ltc_favorite(ltc, 1, L1, "메모") is True
    assert add_ltc_favorite(ltc, 1, L1, None) is False
    assert [r["기관코드"] for r in list_ltc_favorites(ltc, 1)] == [L1]
    assert list_ltc_favorites(ltc, 1)[0]["기관명"] == "시험요양원1"
    assert remove_ltc_favorite(ltc, 1, L1) == 1
    assert remove_ltc_favorite(ltc, 1, L1) == 0
    assert list_ltc_favorites(ltc, 1) == []
