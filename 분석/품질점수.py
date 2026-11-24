"""품질 점수: 병원 x 평가항목 등급 행렬의 1요인 행렬분해와 신뢰도 축소."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, load_sql, query, require_yes, target_db_name  # noqa: E402

MODEL_VERSION = "q1-20261118"
MIN_HOSPITALS = 50  # 항목마다 등급을 받은 병원이 이만큼은 있어야 쓴다
RESULT_DIR = ROOT / "결과"


def load_grade_matrix(conn) -> pd.DataFrame:
    """병원키 x 항목코드 피벗. 등급 50곳 미만 항목과 관측이 없는 병원은 뺀다."""
    rows = query(conn, load_sql("분석/등급행렬.sql"))
    df = pd.DataFrame(rows, columns=["병원키", "항목코드", "등급"])
    df["등급"] = df["등급"].astype(float)
    pv = df.pivot(index="병원키", columns="항목코드", values="등급")
    pv = pv.loc[:, pv.notna().sum(axis=0) >= MIN_HOSPITALS]
    return pv.loc[pv.notna().any(axis=1)]


def soft_impute(X: np.ndarray, k: int, iters: int = 200) -> np.ndarray:
    """빈 칸을 항목평균으로 채우고 rank-k SVD로 다시 채우기를 반복한다."""
    m = np.nanmean(X, 0)
    mask = ~np.isnan(X)
    Z = np.where(mask, X, m)
    L = Z
    for _ in range(iters):
        U, S, Vt = np.linalg.svd(Z - m, full_matrices=False)
        L = m + (U[:, :k] * S[:k]) @ Vt[:k]
        Z = np.where(mask, X, L)
    return L


def rank1_factors(X: np.ndarray, iters: int = 200):
    """X ≈ m + s·vᵀ. ‖v‖=1이고 v의 합이 음수(점수가 클수록 등급 숫자가 작아 좋음)."""
    m = np.nanmean(X, 0)
    mask = ~np.isnan(X)
    Z = np.where(mask, X, m)
    for _ in range(iters):
        U, S, Vt = np.linalg.svd(Z - m, full_matrices=False)
        L = m + (U[:, :1] * S[:1]) @ Vt[:1]
        Z = np.where(mask, X, L)
    U, S, Vt = np.linalg.svd(Z - m, full_matrices=False)
    s, v = U[:, 0] * S[0], Vt[0]
    if v.sum() > 0:
        s, v = -s, -v
    return s, m, v


def _accuracy(pred, actual):
    return float(np.mean(np.clip(np.rint(pred), 1, 5) == actual))


def holdout_eval(X: np.ndarray, ranks=(1, 2, 3), frac: float = 0.2, seeds=range(5)) -> pd.DataFrame:
    """관측 칸의 frac을 가리고 맞힌다. 열: 방법, 시드, RMSE, 정확도."""
    rows = []
    obs = np.argwhere(~np.isnan(X))
    for seed in seeds:
        rng = np.random.default_rng(seed)
        pick = rng.choice(len(obs), size=int(len(obs) * frac), replace=False)
        ij = obs[pick]
        actual = X[ij[:, 0], ij[:, 1]]
        Xtr = X.copy()
        Xtr[ij[:, 0], ij[:, 1]] = np.nan
        gm = np.nanmean(Xtr)
        m = np.nanmean(Xtr, 0)
        m = np.where(np.isnan(m), gm, m)
        preds = {"항목평균": m[ij[:, 1]]}
        dev = np.nanmean(Xtr - m, 1)
        dev = np.where(np.isnan(dev), 0.0, dev)
        preds["항목평균+병원편차"] = m[ij[:, 1]] + dev[ij[:, 0]]
        for k in ranks:
            L = soft_impute(Xtr, k)
            preds[f"rank{k}"] = L[ij[:, 0], ij[:, 1]]
        for name, p in preds.items():
            rows.append({"방법": name, "시드": seed,
                         "RMSE": float(np.sqrt(np.mean((p - actual) ** 2))),
                         "정확도": _accuracy(p, actual)})
    return pd.DataFrame(rows)


def estimate_k(X, s, m, v) -> float:
    """경험적 베이즈: 잡음 분산과 병원 간 분산으로 축소 강도 k를 정한다."""
    mask = ~np.isnan(X)
    resid = (X - (m + np.outer(s, v)))[mask]
    se2 = resid.var()
    J = X.shape[1]
    n_items = mask.sum(1)
    err_i = se2 / (n_items / J)
    tau2 = max(s.var() - err_i.mean(), 1e-6)
    return float(se2 * J / tau2)


def shrink(s: np.ndarray, n_items: np.ndarray, k: float) -> np.ndarray:
    """s̄ + (s - s̄) * n/(n+k): 항목 수가 적을수록 평균 쪽으로 더 당긴다."""
    sbar = s.mean()
    return sbar + (s - sbar) * n_items / (n_items + k)


def contributions(grades, m, v):
    """관측 항목마다 (g_j - m_j) * v_j. 양수 = 점수를 올린 항목."""
    return {j: (g - m[j]) * v[j] for j, g in grades.items()}


def save_results(conn, scores: pd.DataFrame, items: pd.DataFrame) -> None:
    """같은 모델버전 행을 지우고 다시 넣는 한 트랜잭션. 실패하면 되돌린다."""
    srows = [(r.병원키, MODEL_VERSION, float(r.원점수), float(r.축소점수), int(r.평가항목수))
             for r in scores.itertuples()]
    irows = [(MODEL_VERSION, r.항목코드, float(r.항목평균), float(r.요인가중치))
             for r in items.itertuples()]
    try:
        conn.begin()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM 병원품질점수 WHERE 모델버전 = %s", (MODEL_VERSION,))
            cur.execute("DELETE FROM 품질모델_항목 WHERE 모델버전 = %s", (MODEL_VERSION,))
            cur.executemany(
                "INSERT INTO 품질모델_항목 (모델버전, 항목코드, 항목평균, 요인가중치) VALUES (%s,%s,%s,%s)", irows)
            cur.executemany(
                "INSERT INTO 병원품질점수 (병원키, 모델버전, 원점수, 축소점수, 평가항목수) VALUES (%s,%s,%s,%s,%s)", srows)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def _write_holdout_md(hold: pd.DataFrame, n_h: int, n_i: int, items: list, n_obs: int) -> None:
    order = ["항목평균", "항목평균+병원편차", "rank1", "rank2", "rank3"]
    avg = hold.groupby("방법")[["RMSE", "정확도"]].mean().reindex(order)
    lines = ["# 품질 점수 홀드아웃 평가", "",
             f"행렬: 병원 {n_h:,}곳 x 평가항목 {n_i}개, 등급이 있는 칸 {n_obs:,}개. "
             f"항목은 등급을 받은 병원이 {MIN_HOSPITALS}곳 이상인 것만 썼다.", "",
             "쓴 항목코드: " + ", ".join(items), "",
             "관측 칸의 20%를 가리고 나머지로 학습해 가린 칸을 맞혔다. 시드 0~4로 5번 반복했다. "
             "정확도는 예측을 반올림해 1~5로 자른 값이 실제 등급과 같은 비율이다.", "",
             "## 방법별 평균", "", "| 방법 | RMSE | 정확도 |", "|---|---:|---:|"]
    lines += [f"| {m} | {r.RMSE:.4f} | {r.정확도:.4f} |" for m, r in avg.iterrows()]
    lines += ["", "## 시드별 결과", "", "| 방법 | 시드 | RMSE | 정확도 |", "|---|---:|---:|---:|"]
    h = hold.assign(o=hold["방법"].map(order.index)).sort_values(["o", "시드"])
    lines += [f"| {r.방법} | {r.시드} | {r.RMSE:.4f} | {r.정확도:.4f} |" for r in h.itertuples()]
    RESULT_DIR.mkdir(exist_ok=True)
    (RESULT_DIR / "품질점수_홀드아웃.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main(argv=None) -> None:
    db_name = target_db_name()
    require_yes(argv, f"경고: `{db_name}` DB의 병원품질점수·품질모델_항목에서 모델버전 {MODEL_VERSION} 행을 지우고 다시 넣는다. "
                      "분석.규모분석이 채운 규모예측점수·잔차·숨은우수여부가 사라지므로 분석.규모분석을 다시 돌려야 한다. "
                      "결과/품질점수_홀드아웃.md도 다시 쓴다.")
    conn = connect(db_name)
    try:
        pv = load_grade_matrix(conn)
        X = pv.to_numpy(dtype=float)
        hold = holdout_eval(X)
        _write_holdout_md(hold, X.shape[0], X.shape[1], list(pv.columns), int((~np.isnan(X)).sum()))
        s, m, v = rank1_factors(X)
        n_items = (~np.isnan(X)).sum(1)
        k = estimate_k(X, s, m, v)
        print(f"축소 강도 k = {k:.3f}")
        scores = pd.DataFrame({"병원키": pv.index, "원점수": s,
                               "축소점수": shrink(s, n_items, k), "평가항목수": n_items})
        items = pd.DataFrame({"항목코드": pv.columns, "항목평균": m, "요인가중치": v})
        save_results(conn, scores, items)
        print(f"저장: 병원품질점수 {len(scores)}행, 품질모델_항목 {len(items)}행")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
