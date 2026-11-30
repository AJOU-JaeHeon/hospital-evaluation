import json
from pathlib import Path

import pytest

from db import execute, query, run_sql_file
from 적재.장기요양_적재 import load_ltc, match_sggu, normalize_eval, read_xlsx

FIX = Path(__file__).resolve().parent / "fixtures"
XLSX = FIX / "장기요양_소규모.xlsx"


@pytest.fixture
def ltc_db(sample_db):
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    return sample_db


@pytest.fixture
def raw_dir(tmp_path):
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def _eds():
    return json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8"))


def test_read_xlsx_sheets():
    s = read_xlsx(XLSX)
    assert list(s) == ["일반현황", "입소인원", "인력현황", "기관유형코드 정의"]
    assert len(s["일반현황"]) - 1 == 6
    assert s["일반현황"][0][0] == "장기요양기관코드"


def test_normalize_eval_variants():
    eds = _eds()
    std = normalize_eval(eds["20230926"][0], "20230926")
    assert (std["기관코드"], std["평가구분"], std["평가연도"], std["등급"], std["총점"]) == \
           ("11111000001", "정기", 2021, "A", 95.1)
    assert len(std["영역점수"]) == 5 and std["설립주체"] == "법인"
    old = normalize_eval(eds["20231231"][0], "20231231")      # 최종등급·평가점수·기관설립주체
    assert (old["등급"], old["총점"], old["설립주체"]) == ("A", 93.05, "개인")
    assert normalize_eval(eds["20230926"][1], "20230926")["총점"] is None   # 평가총점 None
    new = normalize_eval(eds["20260625"][0], "20260625")
    assert set(new["영역점수"]) == {"기관운영(2025)", "수급자존중(2025)", "서비스제공(2025)", "서비스결과(2025)"}
    assert normalize_eval(eds["20260917"][0], "20260917")["평가구분"] == "수시"
    bad = dict(eds["20230926"][0], 평가등급="Z")
    assert normalize_eval(bad, "20230926") is None


def test_match_sggu(ltc_db):
    rows = read_xlsx(XLSX)["일반현황"]
    got, fails = match_sggu(ltc_db, rows)
    assert got["11111000001"] == ("110000", "110001")
    assert got["13117000001"] == ("260000", "260001")
    assert got["11111000010"] == ("110000", None)
    assert [f["기관코드"] for f in fails] == ["11111000010"]
    # 이름 대응: 행정코드가 다르고 이름이 종로구
    r2 = [rows[0], list(rows[1])]
    r2[1][3], r2[1][4] = "99", "999"
    assert match_sggu(ltc_db, r2)[0]["11111000001"] == ("110000", "110001")


def test_load_ltc_counts(ltc_db, raw_dir):
    st = load_ltc(ltc_db, XLSX, raw_dir)
    assert st["기관수"] == 6 and st["입소기관수"] == 5
    assert sum(st["평가_기관없음수"].values()) == 1
    assert st["시군구실패수"] == 1 and st["정원0기관수"] == 0
    assert st["정원행수"] == 7 and st["평가행수"] == 8
    assert query(ltc_db, "SELECT COUNT(*) n FROM 요양기관_정원")[0]["n"] == 7
    assert st["우편번호_6자리"] == [("11111000003", "123456")]
    assert query(ltc_db, "SELECT 우편번호 z FROM 요양기관 WHERE 기관코드='11111000003'")[0]["z"] is None
    assert query(ltc_db, "SELECT 시도코드 s, 시군구코드 g FROM 요양기관 WHERE 기관코드='11111000010'")[0] == \
           {"s": "110000", "g": None}


def test_dedup_prefers_latest_edition(ltc_db, raw_dir):
    st = load_ltc(ltc_db, XLSX, raw_dir)
    r = query(ltc_db, "SELECT 등급, 원본판 FROM 요양기관_평가 WHERE 기관코드='11111000001' AND 평가연도=2025")
    assert r == [{"등급": "A", "원본판": "20260625"}]
    assert st["판충돌수"] == 1


def test_area_scores_rows(ltc_db, raw_dir):
    st = load_ltc(ltc_db, XLSX, raw_dir)
    n = query(ltc_db, "SELECT COUNT(*) n FROM 요양평가_영역점수 WHERE 기관코드='11111000001' AND 평가연도=2025")[0]["n"]
    assert n == 4
    assert st["영역점수행수"] == 37
    assert query(ltc_db, "SELECT 설립주체 o FROM 요양기관 WHERE 기관코드='11111000001'")[0]["o"] == "법인"


def test_reload_keeps_favorites(ltc_db, raw_dir):
    load_ltc(ltc_db, XLSX, raw_dir)
    execute(ltc_db, "INSERT INTO 관심요양기관 (사용자번호, 기관코드) VALUES (1,'11111000001')")
    st = load_ltc(ltc_db, XLSX, raw_dir)
    assert st["관심요양기관_복원수"] == 1
    assert query(ltc_db, "SELECT COUNT(*) n FROM 관심요양기관")[0]["n"] == 1


def test_run_ltc_step_skips_without_raw(ltc_db, tmp_path, capsys):
    from 적재.적재_실행 import run_ltc_step
    assert run_ltc_step(ltc_db, raw_dir=tmp_path, xlsx=XLSX) is None
    assert "장기요양 원본이 없어 건너뜁니다" in capsys.readouterr().out


def test_run_ltc_step_loads(ltc_db, raw_dir, capsys):
    from 적재.적재_실행 import run_ltc_step
    assert run_ltc_step(ltc_db, raw_dir=raw_dir, xlsx=XLSX)["기관수"] == 6
