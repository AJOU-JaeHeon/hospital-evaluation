import pandas as pd
from 설계.원천확인 import fill_rate, inventory

def test_fill_rate_counts_blank_as_empty():
    assert fill_rate(pd.Series(["a", "", None, " ", "b"])) == 0.4

def test_inventory_rows():
    df = pd.DataFrame({"병원명": ["가", "나"], "전화번호": ["02", None]})
    assert inventory(df, "시험") == [{"원천": "시험", "열": "병원명", "행수": 2, "채움률": 1.0},
                                     {"원천": "시험", "열": "전화번호", "행수": 2, "채움률": 0.5}]
