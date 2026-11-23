import pandas as pd
from urllib.parse import quote, quote_plus
from 적재.인구_수집 import match_population, mask_key

def test_match_population_by_sido_and_name():
    sggu = [{"시군구코드":"230002","시도코드":"230000","시군구명":"대구동구"},
            {"시군구코드":"360804","시도코드":"240000","시군구명":"광주광산구"},
            {"시군구코드":"410000","시도코드":"410000","시군구명":"세종시"}]
    mois = pd.DataFrame({"admmCd":["2711000000","2920000000","3611000000"],
        "ctpvNm":["대구광역시","전남광주통합특별시","세종특별자치시"], "sggNm":["동구","광산구",""],
        "totNmprCnt":["340000","390000","390000"], "hhCnt":["160000","170000","160000"], "statsYm":["202609"]*3})
    pop, codes, unmatched = match_population(sggu, mois)
    assert ("360804","202609",390000,170000) in pop and len(pop) == 3 and unmatched == []
    assert ("2711000000","230002") in codes

def test_match_population_jeju_and_two_goseong():
    sggu = [{"시군구코드":"390200","시도코드":"390000","시군구명":"제주시"},
            {"시군구코드":"320001","시도코드":"320000","시군구명":"고성군"},
            {"시군구코드":"380003","시도코드":"380000","시군구명":"고성군"}]
    mois = pd.DataFrame({"admmCd":["5011000000","5182000000","4882000000"],
        "ctpvNm":["제주특별자치도","강원특별자치도","경상남도"], "sggNm":["제주시","고성군","고성군"],
        "totNmprCnt":["483966","27230","46647"], "hhCnt":["228861","15659","26450"], "statsYm":["202609"]*3})
    pop, codes, unmatched = match_population(sggu, mois)
    assert unmatched == [] and ("390200","202609",483966,228861) in pop
    assert ("5182000000","320001") in codes and ("4882000000","380003") in codes

def test_mask_key_hides_raw_and_encoded():
    key = "ab+c/d=="
    text = f"raw {key} quoted {quote(key, safe='')} plus {quote_plus(key)}"
    out = mask_key(text, key)
    assert "***" in out
    assert key not in out and quote(key, safe="") not in out and quote_plus(key) not in out
