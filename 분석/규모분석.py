"""규모 대비 분석: 병원 규모로 축소점수를 예측하고, 규모에 비해 점수가 높은 병원을 표시한다."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import RandomForestRegressor  # noqa: E402
from sklearn.linear_model import LinearRegression  # noqa: E402
from sklearn.model_selection import KFold, cross_val_predict, cross_val_score  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, load_sql, query, require_yes, target_db_name  # noqa: E402
from 분석.품질점수 import MODEL_VERSION  # noqa: E402

RESULT_DIR = ROOT / "결과"
BASE_COLS = ["총의사수", "의과전문의수", "총병상수", "장비총대수"]


def size_features(conn) -> pd.DataFrame:
    """index 병원키. 규모 변수만 쓴다(축소점수·평가 등급은 넣지 않는다). 과목별 전문의수는 없으면 0."""
    rows = query(conn, load_sql("분석/규모변수.sql"), (MODEL_VERSION,))
    df = pd.DataFrame(rows)
    base = df.drop_duplicates("병원키").set_index("병원키")[BASE_COLS].astype(float)
    sub = df.dropna(subset=["과목명"])
    wide = (sub.pivot_table(index="병원키", columns="과목명", values="과목전문의수", aggfunc="sum")
            .add_prefix("과_").reindex(base.index).fillna(0.0).astype(float))
    return base.join(wide)


def fit_size_model(X: pd.DataFrame, y: pd.Series) -> dict:
    """선형회귀와 RF를 5겹 교차검증한다. 예측은 RF의 cross_val_predict(겹마다 학습에 안 쓴 병원의 예측)."""
    cv = KFold(5, shuffle=True, random_state=0)
    rf = RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=0)
    lin_r2 = cross_val_score(LinearRegression(), X, y, cv=cv, scoring="r2").mean()
    rf_r2 = cross_val_score(rf, X, y, cv=cv, scoring="r2").mean()
    pred = pd.Series(cross_val_predict(rf, X, y, cv=cv), index=X.index)
    imp = pd.Series(rf.fit(X, y).feature_importances_, index=X.columns).sort_values(ascending=False)
    return {"선형_R2": float(lin_r2), "RF_R2": float(rf_r2), "예측": pred, "중요도": imp}


def mark_hidden(residual: pd.Series, n_items: pd.Series, top: float = 0.10, min_items: int = 5) -> pd.Series:
    """평가항목수 min_items 이상인 병원 중 잔차가 상위 top 비율이면 True."""
    ok = n_items >= min_items
    cut = residual[ok].quantile(1 - top)
    return ok & (residual >= cut)


def save_scores(conn, df: pd.DataFrame) -> None:
    """규모예측점수·잔차·숨은우수여부만 UPDATE하는 한 트랜잭션. 실패하면 되돌린다."""
    rows = [(float(r.규모예측점수), float(r.잔차), int(r.숨은우수여부), r.Index, MODEL_VERSION)
            for r in df.itertuples()]
    try:
        conn.begin()
        with conn.cursor() as cur:
            cur.executemany(
                "UPDATE 병원품질점수 SET 규모예측점수 = %s, 잔차 = %s, 숨은우수여부 = %s "
                "WHERE 병원키 = %s AND 모델버전 = %s", rows)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def _plot_importance(imp: pd.Series, r2: float) -> None:
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    top = imp.head(12)[::-1]
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(top.index, top.values, color="#3b6ea5")
    ax.set_xlabel("변수 중요도 (랜덤 포레스트)")
    ax.set_title(f"축소점수를 예측하는 규모 변수 (교차검증 R² {r2:.2f})")
    for i, v in enumerate(top.values):
        ax.text(v, i, f" {v:.3f}", va="center", fontsize=9)
    ax.set_xlim(0, top.max() * 1.15)
    fig.tight_layout()
    RESULT_DIR.mkdir(exist_ok=True)
    fig.savefig(RESULT_DIR / "변수중요도.png", dpi=150)
    plt.close(fig)


def main(argv=None) -> None:
    db_name = target_db_name()
    require_yes(argv, f"경고: `{db_name}` DB의 병원품질점수(모델버전 {MODEL_VERSION})에서 규모예측점수·잔차·숨은우수여부를 "
                      "다시 계산해 UPDATE한다. 결과/규모분석.md와 결과/변수중요도.png도 다시 쓴다.")
    conn = connect(db_name)
    try:
        X = size_features(conn)
        meta = pd.DataFrame(query(conn, "SELECT 병원키, 축소점수, 평가항목수 FROM 병원품질점수 WHERE 모델버전 = %s",
                                  (MODEL_VERSION,))).set_index("병원키").loc[X.index]
        y = meta["축소점수"].astype(float)
        n_items = meta["평가항목수"].astype(int)
        res = fit_size_model(X, y)
        df = pd.DataFrame({"규모예측점수": res["예측"]})
        df["잔차"] = y - df["규모예측점수"]
        df["숨은우수여부"] = mark_hidden(df["잔차"], n_items)
        save_scores(conn, df)
        names = pd.DataFrame(query(conn, "SELECT 병원키, 병원명, 종별코드 FROM 병원")).set_index("병원키")
        top10 = df[df["숨은우수여부"]].sort_values("잔차", ascending=False).head(10)
        top10 = top10.join(names).join(y.rename("축소점수")).join(n_items.rename("평가항목수")).join(X[BASE_COLS])
        _plot_importance(res["중요도"], res["RF_R2"])
        _write_md(X, y, n_items, df, res, top10)
    finally:
        conn.close()


def _write_md(X, y, n_items, df, res, top10) -> None:
    n_hidden = int(df["숨은우수여부"].sum())
    n_elig = int((n_items >= 5).sum())
    imp = res["중요도"].head(10)
    L = ["# 규모 대비 분석 (숨은 우수 병원)", "",
         f"모델버전 {MODEL_VERSION}. 병원 {len(X)}곳, 규모 변수 {X.shape[1]}개"
         f"(총의사수, 의과전문의수, 총병상수, 장비총대수, 과목별 전문의수 {X.shape[1] - 4}개). "
         "목표는 축소점수다. 축소점수와 평가 등급은 변수에 넣지 않았다.", "",
         "교차검증은 `KFold(5, shuffle=True, random_state=0)`이다. RF는 `RandomForestRegressor"
         "(n_estimators=300, min_samples_leaf=3, random_state=0)`다.", "",
         "## 교차검증 R²", "", "| 모델 | R² (5겹 평균) |", "|---|---:|",
         f"| 선형회귀 | {res['선형_R2']:.4f} |", f"| 랜덤 포레스트 | {res['RF_R2']:.4f} |", "",
         "규모예측점수는 RF의 `cross_val_predict` 값이다. 각 병원의 예측은 그 병원을 학습에 쓰지 않은 모델이 낸다. "
         "잔차 = 축소점수 − 규모예측점수.", "",
         "## 숨은 우수 병원", "",
         f"평가항목수 5 이상인 병원 {n_elig}곳 중 잔차 상위 10%, 모두 {n_hidden}곳이다.", "",
         "잔차 상위 10곳:", "",
         "| 순위 | 병원 | 종별 | 축소점수 | 규모예측점수 | 잔차 | 평가항목수 | 총병상수 | 총의사수 |",
         "|---:|---|---|---:|---:|---:|---:|---:|---:|"]
    for i, r in enumerate(top10.itertuples(), 1):
        L.append(f"| {i} | {r.병원명} | {r.종별코드} | {r.축소점수:.3f} | {r.규모예측점수:.3f} | {r.잔차:.3f} "
                 f"| {r.평가항목수} | {int(r.총병상수)} | {int(r.총의사수)} |")
    L += ["", "## 변수 중요도 상위 10", "", "| 변수 | 중요도 |", "|---|---:|"]
    L += [f"| {k} | {v:.4f} |" for k, v in imp.items()]
    L += ["", "그림: `결과/변수중요도.png`", "",
          "## 해석", "",
          "숨은 우수는 \"규모로 예측한 점수보다 실제 축소점수가 높다\"는 통계적 신호다. 병원이 좋다는 판단이 아니다. "
          "규모 변수에 없는 요인(지역, 환자 구성, 평가 대상 항목의 종류)도 잔차에 들어간다.", ""]
    RESULT_DIR.mkdir(exist_ok=True)
    (RESULT_DIR / "규모분석.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
