import numpy as np
from 분석.품질점수 import rank1_factors, holdout_eval, shrink, contributions, estimate_k

def synthetic(n=300, J=12, miss=0.4, seed=0):
    rng = np.random.default_rng(seed)
    s = rng.normal(size=n); v = -rng.uniform(0.3, 1.0, J)
    X = 3 + np.outer(s, v) + rng.normal(0, 0.3, (n, J))
    X[rng.random((n, J)) < miss] = np.nan
    return np.clip(X, 1, 5), s

def test_recovers_synthetic_factor():
    X, s_true = synthetic()
    s, m, v = rank1_factors(X)
    assert np.corrcoef(s, s_true)[0, 1] > 0.95 and v.sum() < 0

def test_higher_score_means_better_grades():
    X = np.array([[1, 1, 1, 2], [5, 5, 4, 5], [3, 3, 3, 3], [2, 1, 2, 1]], float)
    s, _, _ = rank1_factors(X)
    assert s[0] > s[2] > s[1]

def test_holdout_rank1_beats_item_mean():
    X, _ = synthetic()
    df = holdout_eval(X, seeds=range(2)).groupby("방법")["RMSE"].mean()
    assert df["rank1"] < df["항목평균"]

def test_shrink_pulls_few_items_harder():
    s = np.array([2.0, 2.0, -1.0, -1.0]); n = np.array([2, 15, 10, 10])
    out = shrink(s, n, k=5.0)
    assert abs(out[0] - s.mean()) < abs(out[1] - s.mean())

def test_estimate_k_positive():
    X, _ = synthetic(); s, m, v = rank1_factors(X)
    assert estimate_k(X, s, m, v) > 0

def test_contributions_sign():
    c = contributions({"12": 1.0, "19": 5.0}, {"12": 2.0, "19": 3.0}, {"12": -0.5, "19": -0.5})
    assert c["12"] > 0 and c["19"] < 0
