import pandas as pd, pytest
from 적재.정제 import *

@pytest.mark.parametrize("raw,exp", [("1",("등급",1)),("3.0",("등급",3)),("등급제외",("등급제외",None)),
    ("양호",("양호",None)),("0",None),("",None),(None,None),("6",None),
    (3,("등급",3)),(3.0,("등급",3)),(0,None),(6,None),(True,None),(float("nan"),None)])
def test_parse_grade(raw, exp):
    assert parse_grade(raw) == exp

def test_total_beds_ignores_non_inpatient():
    row = {c: 1 for c in BED_COLUMNS} | {"수술실병상수": 9, "응급실병상수": 9, "분만실병상수": 9, "물리치료실병상수": 9}
    assert total_beds(row) == 11
    assert total_beds({"일반입원실일반병상수": float("nan")}) == 0
    assert total_beds({"일반입원실일반병상수": "12", "격리병실병상수": ""}) == 12

def test_assign_sido_moves_gwangju_districts():
    assert assign_sido("360000", "360804") == "240000"
    assert unify_sggu_code("240001") == "360801" and assign_sido("240000", "360801") == "240000"
    assert assign_sido("360000", "360300") == "360000"

def test_assign_sido_keeps_gyeonggi_gwangju():
    assert assign_sido("310000", "312600") == "310000"

def test_hira_and_mois_keys_match():
    assert hira_sggu_key("대구", "대구동구") == mois_sggu_key("동구")
    assert hira_sggu_key("경기", "수원장안구") == mois_sggu_key("수원시 장안구") == "수원장안구"
    assert hira_sggu_key("부산", "부산진구") == mois_sggu_key("부산진구")
    assert hira_sggu_key("경기", "광주시") == mois_sggu_key("광주시")
    assert hira_sggu_key("제주", "제주시") == mois_sggu_key("제주시") == "제주시"
    assert hira_sggu_key("강원", "고성군") == mois_sggu_key("고성군") == hira_sggu_key("경남", "고성군")

def test_mois_sido_and_key_sejong():
    assert mois_sido_code("세종특별자치시", "") == "410000"
    assert hira_sggu_key("세종", "세종시") == mois_sggu_key("") == "세종"

def test_mois_sido_splits_merged_gwangju():
    assert mois_sido_code("전남광주통합특별시", "광산구") == "240000"
    assert mois_sido_code("전남광주통합특별시", "목포시") == "360000"
    assert mois_sido_code("전북특별자치도", "전주시 완산구") == "350000"

@pytest.mark.parametrize("ctpv,sgg,code", [
    ("서울특별시","종로구","110000"), ("부산광역시","중구","210000"), ("인천광역시","중구","220000"),
    ("대구광역시","동구","230000"), ("광주광역시","동구","240000"), ("대전광역시","동구","250000"),
    ("울산광역시","동구","260000"), ("경기도","수원시","310000"), ("강원특별자치도","고성군","320000"),
    ("강원도","고성군","320000"), ("충청북도","청주시","330000"), ("충청남도","천안시","340000"),
    ("전북특별자치도","전주시","350000"), ("전라북도","전주시","350000"), ("전라남도","목포시","360000"),
    ("경상북도","포항시","370000"), ("경상남도","고성군","380000"), ("제주특별자치도","제주시","390000"),
    ("세종특별자치시","","410000")])
def test_mois_sido_code_all_names(ctpv, sgg, code):
    assert mois_sido_code(ctpv, sgg) == code

def test_drop_parent_cities():
    df = pd.DataFrame({"ctpvNm": ["경기도"]*3, "sggNm": ["수원시", "수원시 장안구", "광주시"]})
    assert list(drop_parent_cities(df)["sggNm"]) == ["수원시 장안구", "광주시"]


@pytest.mark.parametrize("raw,exp", [("nan", None), ("NaN", None), ("inf", None), ("-inf", None), (" 3 ", ("등급", 3))])
def test_parse_grade_nan_strings(raw, exp):
    assert parse_grade(raw) == exp
