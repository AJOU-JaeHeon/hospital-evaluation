"""요양병원 항목 10 등급을 병원 특성으로 맞춰 본다. 음성 결과(못 맞힘)를 정직하게 남기는 분석이다."""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, load_sql, query  # noqa: E402

RESULT_DIR = ROOT / "결과"
REF_DATE = date(2026, 11, 3)  # 병원평가정보서비스 조회일(02_데이터/데이터_목록.md). 오늘 날짜를 쓰지 않는다.
NURSE_COLS = [f"간호_{c}" for c in ("01", "02", "03", "04", "05", "06")]
NURSE_NAMES = {"01": "건강보험", "02": "의료급여", "03": "의사인력", "04": "간호인력",
               "05": "건강보험(환자수)", "06": "의료급여(환자수)"}


def majority_baseline(y: pd.Series) -> float:
    """항상 가장 많은 등급을 고르는 기준선의 정확도."""
    return float(y.value_counts(normalize=True).iloc[0])


def load_data(conn):
    df = pd.DataFrame(query(conn, load_sql("분석/요양병원변수.sql"))).set_index("병원키")
    y = df["등급"].astype(int)
    X = df[["총의사수", "의과전문의수", "총병상수", "장비총대수"]].astype(float)
    X["개설후연수"] = [(REF_DATE - d).days / 365.25 for d in df["개설일"]]
    for c in NURSE_COLS:  # '1'~'6'은 숫자, 'A'·'S'와 없는 값은 결측
        X[c] = pd.to_numeric(df[c], errors="coerce")
    # 이 병원들에 값이 하나도 없는 간호등급 유형은 열에서 뺀다(채울 중앙값이 없다)
    empty = [c for c in NURSE_COLS if X[c].notna().sum() == 0]
    return X.drop(columns=empty), y, empty


def evaluate(X, y) -> pd.DataFrame:
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    models = {
        # 결측은 중앙값으로 채운다. 채우기는 파이프라인 안이라 겹마다 학습 병원에서만 계산한다.
        "다항 로지스틱 회귀": make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                      LogisticRegression(max_iter=2000, random_state=0)),
        "RF 분류": make_pipeline(SimpleImputer(strategy="median"),
                               RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=0)),
    }
    rows = [{"모델": "최빈 등급 기준선", "정확도": majority_baseline(y),
             "±1등급 정확도": float((np.abs(y - y.value_counts().idxmax()) <= 1).mean()),
             "macro F1": float(f1_score(y, np.full(len(y), y.value_counts().idxmax()), average="macro",
                                        zero_division=0))}]
    for name, m in models.items():
        p = cross_val_predict(m, X, y, cv=cv)
        rows.append({"모델": name, "정확도": float((p == y).mean()),
                     "±1등급 정확도": float((np.abs(p - y.to_numpy()) <= 1).mean()),
                     "macro F1": float(f1_score(y, p, average="macro", zero_division=0))})
    return pd.DataFrame(rows)


def main() -> None:
    conn = connect()
    try:
        X, y, empty = load_data(conn)
    finally:
        conn.close()
    res = evaluate(X, y)
    dist = y.value_counts().sort_index()
    L = ["# 요양병원 등급 분석 (음성 결과)", "",
         f"요양병원(종별 28) {len(y)}곳의 항목 10 등급(결과구분 '등급', 1~5)을 병원 특성으로 맞혀 봤다. "
         "등급제외 6건은 뺐다.", "",
         "등급 분포: " + ", ".join(f"{k}등급 {v}곳" for k, v in dist.items()), "",
         "변수: " + ", ".join(X.columns) + ".",
         f"개설후연수는 `병원.개설일`부터 {REF_DATE.isoformat()}(병원평가정보서비스 조회일)까지의 해(365.25일)다. "
         "오늘 날짜를 쓰지 않아 결과가 다시 나온다.",
         "간호등급은 '1'~'6'을 숫자로, 'A'·'S'와 기록이 없는 경우를 결측으로 했다. "
         + ("요양병원에 값이 하나도 없는 유형(" + ", ".join(f"{c[-2:]} {NURSE_NAMES[c[-2:]]}" for c in empty)
            + ")은 열에서 뺐다. " if empty else "")
         + "남은 결측은 중앙값으로 채웠다. 채우기는 파이프라인 안에서 학습 겹마다 학습 병원만으로 계산해 검증 병원 정보가 새지 않는다.", "",
         "평가: `StratifiedKFold(5, shuffle=True, random_state=0)`. 튜닝은 하지 않았다. "
         "RF는 `n_estimators=300, min_samples_leaf=3, random_state=0`, 로지스틱은 표준화 뒤 기본 규제다. "
         "±1등급 정확도는 예측이 실제 등급과 1등급 이하로 차이 나는 비율이다.", "",
         "## 결과", "", "| 모델 | 정확도 | ±1등급 정확도 | macro F1 |", "|---|---:|---:|---:|"]
    L += [f"| {r.모델} | {r.정확도:.4f} | {r._3:.4f} | {r._4:.4f} |" for r in res.itertuples()]
    base = res.iloc[0]
    best = res.iloc[1:].sort_values("정확도").iloc[-1]
    gap = best.정확도 - base.정확도
    L += ["", "## 해석", "",
          f"기준선(항상 {y.value_counts().idxmax()}등급)의 정확도는 {base.정확도:.4f}다. "
          f"두 모델 중 높은 쪽({best.모델})이 {best.정확도:.4f}로 기준선보다 {gap:+.4f}만 높다. "
          "정확도로 보면 병원 특성은 등급을 거의 설명하지 못한다. "
          "macro F1은 기준선보다 높지만 절대값이 낮아, 등급을 고르게 맞히지 못하는 것은 같다. "
          "±1등급 정확도도 기준선과 가깝다(등급이 3등급 근처에 몰려 있어 3등급만 찍어도 높게 나온다).", "",
          "뜻: 요양병원의 항목 10 등급은 의사·병상·장비·개설 연도·간호등급 같은 규모·인력 변수로 대신 알 수 없다. "
          "그래서 이 프로젝트는 요양병원 등급을 예측하지 않고, 앱 기능으로도 만들지 않는다. 공식 등급을 그대로 보여 주는 쪽이 맞다. "
          "이 분석은 위 변수만 봤다. 다른 변수가 설명할 가능성은 이 표로 말할 수 없다.", ""]
    print("\n".join(L))
    RESULT_DIR.mkdir(exist_ok=True)
    (RESULT_DIR / "요양병원_음성결과.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
