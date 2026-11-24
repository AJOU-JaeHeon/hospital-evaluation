import pandas as pd
from 분석.규모분석 import mark_hidden
from 분석.요양병원_음성결과 import majority_baseline

def test_mark_hidden_top_ten_percent():
    r = pd.Series(range(20), index=[f"H{i}" for i in range(20)], dtype=float)
    n = pd.Series(10, index=r.index)
    assert set(r.index[mark_hidden(r, n)]) == {"H19", "H18"}

def test_mark_hidden_requires_min_items():
    r = pd.Series(range(20), index=[f"H{i}" for i in range(20)], dtype=float)
    n = pd.Series(10, index=r.index); n["H19"] = 3
    assert not mark_hidden(r, n)["H19"]

def test_majority_baseline():
    assert majority_baseline(pd.Series([3, 3, 1, 2])) == 0.5
