from pathlib import Path

import pandas as pd

from 적재.고령인구_수집 import ELDERLY_COLUMNS, base_month, match_elderly, read_csv, sum_elderly

FIXTURE = Path(__file__).parent / "fixtures" / "고령인구_소규모.csv"


def test_elderly_columns_cover_65_to_109_and_110_plus():
    assert len(ELDERLY_COLUMNS) == 45 * 2 + 2
    assert "65세남자" in ELDERLY_COLUMNS and "109세여자" in ELDERLY_COLUMNS
    assert "64세남자" not in ELDERLY_COLUMNS and "110세이상 여자" in ELDERLY_COLUMNS


def test_elderly_sum_65_plus():
    df = read_csv(FIXTURE)
    first = df.iloc[0]
    expected = sum(int(first[c]) for c in df.columns
                   if c.endswith(("남자", "여자")) and c not in ("남자", "여자")
                   and (c.startswith("110") or (c[:-3].rstrip("세").isdigit() and int(c.split("세")[0]) >= 65)))
    grouped = sum_elderly(df)
    row = grouped[(grouped["ctpvNm"] == first["시도명"]) & (grouped["sggNm"] == first["시군구명"])]
    assert expected > 0
    assert int(row["elderly"].iloc[0]) == int(df[(df["시도명"] == first["시도명"])
                                               & (df["시군구명"] == first["시군구명"])][ELDERLY_COLUMNS].sum().sum())
    assert int(df.loc[df.index[0], ELDERLY_COLUMNS].sum()) == expected


def test_base_month_from_file():
    assert base_month(read_csv(FIXTURE)) == "202610"


def test_match_same_rules_as_population():
    grouped = sum_elderly(read_csv(FIXTURE))
    sggu = [{"시군구코드": "110001", "시도코드": "110000", "시군구명": "종로구"},
            {"시군구코드": "310001", "시도코드": "310000", "시군구명": "수원장안구"},
            {"시군구코드": "410000", "시도코드": "410000", "시군구명": "세종시"},
            {"시군구코드": "320001", "시도코드": "320000", "시군구명": "고성군"},
            {"시군구코드": "380003", "시도코드": "380000", "시군구명": "고성군"},
            {"시군구코드": "999999", "시도코드": "110000", "시군구명": "없는구"}]
    matched, unmatched = match_elderly(sggu, grouped)
    assert set(matched) == {"110001", "310001", "410000", "320001", "380003"}
    assert len(unmatched) == 1 and unmatched[0].startswith("999999")
    assert all(0 <= e <= t for e, t in matched.values())


def test_fixture_same_sggu_count_as_group():
    df = read_csv(FIXTURE)
    assert len(sum_elderly(df)) == df[["시도명", "시군구명"]].drop_duplicates().shape[0]


def test_no_key_in_module(tmp_path):
    src = (Path(__file__).parent.parent / "적재" / "고령인구_수집.py").read_text(encoding="utf-8")
    assert "serviceKey" not in src and "DATA_GO_KR" not in src


def test_write_section_replaces_own_section_only(tmp_path):
    from 적재.고령인구_수집 import SECTION, write_section
    path = tmp_path / "적재검증.md"
    path.write_text("표\n\n## 인구 결합 (202609)\n\n- 인구 줄\n\n## 장기요양 적재\n\n- 장기요양 줄\n", encoding="utf-8")
    write_section(["", f"{SECTION} (첫째)", "", "- 첫 값"], path)
    write_section(["", f"{SECTION} (둘째)", "", "- 둘째 값"], path)
    text = path.read_text(encoding="utf-8")
    assert text.count(SECTION) == 1 and "둘째 값" in text and "첫 값" not in text
    assert "- 인구 줄" in text and "- 장기요양 줄" in text
    write_section(["", f"{SECTION} (셋째)"], path)  # 고령 절이 가운데 있어도 뒤 절은 남는다
    assert path.read_text(encoding="utf-8").count(SECTION) == 1
