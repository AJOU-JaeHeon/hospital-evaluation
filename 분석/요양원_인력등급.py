"""요양원 인력 비율과 평가 등급(A~E)의 관계를 본다. 약한 결과도 있는 그대로 남기는 분석이다. 인과를 말하지 않는다."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import f1_score  # noqa: E402
from sklearn.model_selection import StratifiedKFold, cross_val_predict  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import OneHotEncoder, StandardScaler  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, load_sql, query  # noqa: E402

RESULT_DIR = ROOT / "결과"
FIG_DIR = RESULT_DIR / "그림"
GRADES = ["A", "B", "C", "D", "E"]
NUM = ["요양보호사당정원", "간호인력당정원", "입소정원"]
FLAG = ["사회복지사유무", "의사유무"]
CAT = ["유형", "설립주체", "시도코드"]
SPEARMAN_VARS = ["요양보호사당정원", "간호인력당정원", "사회복지사유무", "의사유무", "입소정원"]
COLUMNS = ["기관코드", "등급", "요양보호사당정원", "간호인력당정원", "사회복지사유무", "의사유무",
           "입소정원", "유형", "설립주체", "시도코드"]


def load_frame(conn, 평가연도: int = 2025) -> pd.DataFrame:
    rows = query(conn, load_sql("분석/요양원_인력등급.sql"), (평가연도,))
    df = pd.DataFrame(rows, columns=COLUMNS)
    for c in ["요양보호사당정원", "간호인력당정원", "입소정원", *FLAG]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df


def dementia_undercount(conn, codes) -> dict:
    """치매전담실(G·M) 정원이 있는 기관 수, 입소 정원이 그보다 작은 기관 수, 그중 분석 대상(codes)에 든 수."""
    rows = query(conn, load_sql("분석/요양원_치매전담실.sql"))
    codes = set(codes)
    under = [r for r in rows if int(r["과소"])]
    return {"전체": len(rows), "과소": len(under), "과소_대상": sum(r["기관코드"] in codes for r in under)}


def majority_baseline(y: pd.Series) -> float:
    return float(y.value_counts(normalize=True).iloc[0])


def _models():
    pre_log = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), NUM + FLAG),
        ("cat", make_pipeline(SimpleImputer(strategy="constant", fill_value="미상"),
                              OneHotEncoder(handle_unknown="ignore")), CAT)])
    pre_rf = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), NUM + FLAG),
        ("cat", make_pipeline(SimpleImputer(strategy="constant", fill_value="미상"),
                              OneHotEncoder(handle_unknown="ignore")), CAT)])
    return {
        "다항 로지스틱 회귀": make_pipeline(pre_log, LogisticRegression(max_iter=3000, random_state=0)),
        "RF 분류": make_pipeline(pre_rf, RandomForestClassifier(n_estimators=300, min_samples_leaf=3,
                                                                random_state=0)),
    }


def _prep_categories(df: pd.DataFrame) -> pd.DataFrame:
    X = df[NUM + FLAG + CAT].copy()
    for c in CAT:
        X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
    return X


def analyze(df: pd.DataFrame, seed: int = 0) -> dict:
    df = df.reset_index(drop=True)
    n = len(df)
    y_letter = df["등급"].astype(str)
    y_num = y_letter.map({g: i + 1 for i, g in enumerate(GRADES)})
    base = majority_baseline(y_letter) if n else float("nan")
    major = y_letter.value_counts().idxmax() if n else None
    miss_any = df[["요양보호사당정원", "간호인력당정원"]].isna().any(axis=1)
    res = {
        "대상수": int(n),
        "결측수": int(miss_any.sum()),
        "요양보호사결측수": int(df["요양보호사당정원"].isna().sum()),
        "간호인력결측수": int(df["간호인력당정원"].isna().sum()),
        "정원0수": int((df["입소정원"] == 0).sum()),
        "등급분포": {g: int((y_letter == g).sum()) for g in GRADES},
        "최빈등급": major,
        "기준선정확도": base,
        "seed": seed,
    }
    ok = df["간호인력당정원"].notna() & df["입소정원"].notna()
    res["간호비율_입소정원_rho"] = (float(spearmanr(df.loc[ok, "간호인력당정원"], df.loc[ok, "입소정원"]).statistic)
                              if ok.sum() >= 3 and df.loc[ok, "간호인력당정원"].nunique() > 1 and df.loc[ok, "입소정원"].nunique() > 1
                              else float("nan"))
    sp, spn = {}, {}
    for v in SPEARMAN_VARS:
        ok = df[v].notna() & y_num.notna()
        spn[v] = int(ok.sum())
        if ok.sum() >= 3 and df.loc[ok, v].nunique() > 1 and y_num[ok].nunique() > 1:
            r = spearmanr(df.loc[ok, v], y_num[ok])
            sp[v] = (float(r.statistic), float(r.pvalue))
        else:
            sp[v] = (float("nan"), float("nan"))
    res["스피어만"], res["스피어만_n"] = sp, spn

    rows = [{"모델": "최빈 등급 기준선", "정확도": base,
             "±1등급 정확도": float((np.abs(y_num - (GRADES.index(major) + 1)) <= 1).mean()) if n else float("nan"),
             "macro F1": float(f1_score(y_letter, np.full(n, major), average="macro", zero_division=0)) if n else float("nan")}]
    counts = y_letter.value_counts()
    k = int(min(5, counts.min())) if n else 0
    if counts.size < 2:  # 등급이 한 가지뿐이면 맞힐 것이 없다. 모델도 그 등급을 고른다.
        res["모델정확도"], res["모델종류"] = 1.0, "최빈 등급(등급이 한 가지뿐)"
        res["모델표"], res["교차검증겹수"] = rows, 0
        return res
    if k < 2:
        res["모델정확도"], res["모델종류"] = float("nan"), "교차검증 불가(등급별 기관이 2곳 미만)"
        res["모델표"], res["교차검증겹수"] = rows, 0
        return res
    X = _prep_categories(df)
    cv = StratifiedKFold(k, shuffle=True, random_state=seed)
    best_name, best_acc = None, -1.0
    for name, m in _models().items():
        p = pd.Series(cross_val_predict(m, X, y_letter, cv=cv), index=df.index)
        acc = float((p == y_letter).mean())
        rows.append({"모델": name, "정확도": acc,
                     "±1등급 정확도": float((np.abs(p.map({g: i + 1 for i, g in enumerate(GRADES)}) - y_num) <= 1).mean()),
                     "macro F1": float(f1_score(y_letter, p, average="macro", zero_division=0))})
        if acc > best_acc:
            best_name, best_acc = name, acc
    res["모델정확도"], res["모델종류"] = best_acc, best_name
    res["모델표"], res["교차검증겹수"] = rows, k
    return res


def _fmt_p(p: float) -> str:
    if p != p:
        return "—"
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def _interpretation(res: dict) -> list[str]:
    """해석 절. 연관만 말하고 인과·기준 판단은 하지 않는다. 숫자는 모두 res에서 온다."""
    sp = res["스피어만"]
    rb, rn = sp["요양보호사당정원"][0], sp["간호인력당정원"][0]
    L = ["## 해석", ""]
    if not res.get("교차검증겹수"):
        return L + ["교차검증을 하지 못해 모델과 기준선을 비교하지 않았다.", ""]
    tab = {r["모델"]: r for r in res["모델표"]}
    base = tab["최빈 등급 기준선"]
    models = [r for r in res["모델표"] if r["모델"] != "최빈 등급 기준선"]
    gap = res["모델정확도"] - res["기준선정확도"]
    mf = ", ".join(f"{r['모델']} {r['macro F1']:.4f}" for r in models)
    L += [f"기준선(항상 {res['최빈등급']}등급)의 정확도는 {res['기준선정확도']:.4f}, 두 모델 중 높은 쪽({res['모델종류']})은 "
          f"{res['모델정확도']:.4f}로 {gap:+.4f} 높다. 인력·규모·유형·설립주체·시도를 모두 써도 등급을 정확히 맞히는 비율은 조금만 올라간다. "
          f"macro F1은 기준선({base['macro F1']:.4f})보다 높지만 절대값이 낮아({mf}), 등급을 고르게 맞히지 못한다.", ""]
    low = [r for r in models if r["±1등급 정확도"] < base["±1등급 정확도"]]
    if low:
        L += [f"±1등급 정확도는 기준선 {base['±1등급 정확도']:.4f}보다 "
              + ", ".join(f"{r['모델']}({r['±1등급 정확도']:.4f})" for r in low)
              + "이 낮다. 등급이 가운데에 몰려 있어 가운데 등급만 찍어도 높게 나오기 때문이다. 이 기준으로는 모델이 기준선보다 나쁘다.", ""]
    L += [f"상관: 요양보호사 1명당 정원은 등급 숫자와 rho {rb:+.4f}로 약한 양의 연관이다. 요양보호사 1명이 맡는 정원이 많을수록 등급이 나쁜 쪽(D·E)에 있는 경향이 있다. "
          f"간호 인력 1명당 정원은 rho {rn:+.4f}로 부호가 반대이고 크기가 거의 0이다. "
          f"이 비율은 분자가 입소 정원이고, 입소 정원과 스피어만 상관이 {res['간호비율_입소정원_rho']:+.4f}다. "
          f"입소 정원은 등급과 rho {sp['입소정원'][0]:+.4f}로 연관되어 있다. 그래서 간호 비율의 상관은 규모(정원)와 섞여 있어 따로 읽을 수 없다. "
          "표본이 커서 p값은 작게 나오지만 크기는 작다. 이 분석은 규모를 통제해 다시 계산하지 않았다.", "",
          "뜻: 인력 비율은 등급과 약한 연관이 있으나, 이 변수들로 등급을 대신 맞힐 수는 없다. 인과는 말하지 않는다. "
          "화면 8의 인력 비율 옆에 \"분석 결과 등급과의 관계\" 한 줄을 넣을지는 사용자가 정한다(이 문서에서는 넣지 않았다). "
          f"모델은 같은 교차검증 정확도가 높은 쪽으로 골랐고 그 값을 그대로 보고했다. 선택 편향으로 {res['모델정확도']:.4f}가 약간 낙관적일 수 있다.", ""]
    return L


def _dementia_line(res: dict) -> str:
    d = res.get("치매전담실")
    base = ("- 치매전담실(유형코드 G·M) 정원은 입소 정원에서 뺐다. 치매전담실이 있는 기관은 입소 정원이 실제 정원보다 작게 잡혀 "
            "이 기관들의 비율은 실제와 다를 수 있다(정원 과소 계상).")
    if not d:
        return base
    return (base + f" 치매전담실 정원이 있는 {d['전체']}곳(평가 연도 무관) 중 입소 정원이 치매전담실 정원보다 작은 기관이 {d['과소']}곳이다. "
            f"이 {d['과소']}곳 중 이 분석 대상(2025년 평가)에 든 기관은 {d['과소_대상']}곳이다.")


def render_report(res: dict, ref: dict | None = None, ref_year: int = 2021, year: int = 2025,
                  figures: list[str] | None = None) -> str:
    """결과 문서 본문. 모든 숫자는 res(analyze 결과)에서 가져온다."""
    n, miss = res["대상수"], res["결측수"]
    dist = ", ".join(f"{g}등급 {res['등급분포'][g]}곳" for g in GRADES)
    L = ["# 요양원 인력 비율과 평가 등급 분석", "",
         f"입소시설(요양원·공동생활가정) 중 {year}년 정기평가가 있는 {n}곳의 등급(A~E)과 인력 비율의 관계를 봤다. "
         "질문은 인력이 넉넉한 요양원이 평가 등급이 좋은가다. 인과는 말하지 않는다.", "",
         f"등급 분포: {dist}.", "",
         "변수: 요양보호사 1명당 정원, 간호 인력 1명당 정원(간호사+간호조무사), 사회복지사 유무, 의사(전임·촉탁) 유무, 입소 정원, "
         "유형(정원이 가장 큰 입소 유형), 설립주체, 시도. 비율은 값이 클수록 인력 1명이 맡는 정원이 많다(인력이 적다).", "",
         "## 결측 처리", "",
         f"- 결측 {miss}곳(두 비율 중 하나라도 비어 있는 기관). 버리지 않고 대상 {n}곳에 모두 남겼다.",
         f"- 요양보호사 비율 결측 {res['요양보호사결측수']}곳, 간호 인력 비율 결측 {res['간호인력결측수']}곳.",
         f"- 입소 정원이 0인 기관은 {res['정원0수']}곳이다. 치매전담실 정원만 있어 입소 정원 합에 아무것도 들어가지 않은 기관이며, "
         "비율을 0이 아니라 결측으로 뒀다. 요양보호사나 간호 인력이 0명인 기관도 비율을 결측으로 뒀다(0으로 나눌 수 없다).",
         "- 상관은 두 변수가 모두 있는 기관만으로 계산한다(변수별 기관 수를 표에 적었다). "
         "분류 모델은 숫자 결측을 중앙값, 범주 결측을 '미상'으로 채웠고, 채우기는 파이프라인 안에서 학습 겹마다 학습 기관만으로 계산한다.", "",
         "## 등급과 변수의 스피어만 상관", "",
         "등급을 A=1, B=2, C=3, D=4, E=5로 바꿔 계산했다. 양의 상관은 값이 클수록 등급이 나쁘다는 뜻이다.", "",
         "| 변수 | 기관 수 | rho | p값 |", "|---|---:|---:|---:|"]
    for v in SPEARMAN_VARS:
        rho, p = res["스피어만"][v]
        L.append(f"| {v} | {res['스피어만_n'][v]} | {'—' if rho != rho else f'{rho:+.4f}'} | {_fmt_p(p)} |")
    L += ["", "## 모델과 기준선", ""]
    if res.get("교차검증겹수"):
        L += [f"평가: `StratifiedKFold({res['교차검증겹수']}, shuffle=True, random_state={res['seed']})`. 튜닝은 하지 않았다. "
              "RF는 `n_estimators=300, min_samples_leaf=3, random_state=0`(모델 안 시드는 고정), 로지스틱은 수치 표준화·범주 원-핫 뒤 기본 규제다. "
              "±1등급 정확도는 예측이 실제 등급과 1등급 이하로 차이 나는 비율이다.", "",
              "| 모델 | 정확도 | ±1등급 정확도 | macro F1 |", "|---|---:|---:|---:|"]
        L += [f"| {r['모델']} | {r['정확도']:.4f} | {r['±1등급 정확도']:.4f} | {r['macro F1']:.4f} |" for r in res["모델표"]]
        gap = res["모델정확도"] - res["기준선정확도"]
        L += ["", f"기준선(항상 {res['최빈등급']}등급)의 정확도는 {res['기준선정확도']:.4f}다. "
                  f"두 모델 중 높은 쪽({res['모델종류']})이 {res['모델정확도']:.4f}로 기준선과 {gap:+.4f} 차이가 난다.", ""]
    else:
        L += [f"기준선(항상 {res['최빈등급']}등급)의 정확도는 {res['기준선정확도']:.4f}다. 모델: {res['모델종류']}.", ""]
    L += _interpretation(res)
    if figures:
        L += ["## 그림", ""] + [f"- `{f}`" for f in figures] + ["",
              "상자 그림의 이상값은 그리지 않았다(그림 읽기를 위해서이며 표의 값에는 모두 들어 있다).", ""]
    if ref:
        L += [f"## 참고: {ref_year}년 평가와 현재 인력", "",
              f"{ref_year}년 정기평가가 있는 {ref['대상수']}곳의 등급을 2026-06 기준 인력과 이었다. 평가와 인력의 시점이 "
              "4~5년 어긋나 본 분석에서는 뺐고 참고로만 적는다. 이 사이에 기관이 바뀌었을 수 있다. "
              "평가 지표는 주기마다 다르다(2021년 평가는 이전 주기 지표다). 정확도는 위와 같이 모델을 고른 같은 교차검증 값이다.", "",
              "| 변수 | 기관 수 | rho | p값 |", "|---|---:|---:|---:|"]
        for v in SPEARMAN_VARS:
            rho, p = ref["스피어만"][v]
            L.append(f"| {v} | {ref['스피어만_n'][v]} | {'—' if rho != rho else f'{rho:+.4f}'} | {_fmt_p(p)} |")
        if ref.get("교차검증겹수"):
            L += ["", f"기준선 정확도 {ref['기준선정확도']:.4f}, 모델({ref['모델종류']}) 정확도 {ref['모델정확도']:.4f}."]
        L.append("")
    L += ["## 한계", "",
          "- 이 분석은 인과를 말하지 않는다. 상관이 있어도 인력이 등급을 올렸다는 뜻이 아니고, 없다고 해서 영향이 없다는 뜻도 아니다.",
          f"- 시점 차이: 평가는 {year}년, 인력과 정원은 2026-06-10 시설 현황이다. 그 사이 인력이 바뀌었을 수 있다.",
          "- 평가 지표 안에 인력 항목이 이미 들어 있을 수 있다. 그러면 인력과 등급의 관계는 평가 방식에서 나온 것일 수 있다(평가 지표 구성은 이 분석에서 확인하지 않았다).",
          _dementia_line(res),
          f"- 결측 {miss}곳은 상관 계산에서 빠진다. 결측이 무작위인지는 확인하지 않았다.",
          "- 이 분석은 위 변수만 봤다. 다른 변수가 설명할 가능성은 이 표로 말할 수 없다. 법정 인력 배치 기준과의 비교는 하지 않았다.", ""]
    return "\n".join(L)


def _plot_box(df: pd.DataFrame, col: str, label: str, fname: str, n: int) -> str:
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    data = [df.loc[df["등급"] == g, col].dropna().to_numpy() for g in GRADES]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.boxplot(data, tick_labels=[f"{g}\n(n={len(d)})" for g, d in zip(GRADES, data)], showfliers=False,
               patch_artist=True, boxprops={"facecolor": "#9dbbd8"}, medianprops={"color": "#1f3b5c"})
    ax.set_xlabel("평가 등급(2025 정기평가)")
    ax.set_ylabel(label)
    ax.set_title(f"등급별 {label} (대상 {n}곳, 이상값 생략)")
    fig.tight_layout()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    path = FIG_DIR / fname
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return f"결과/그림/{fname}"


def main() -> None:
    conn = connect("hospital")
    with conn.cursor() as cur:  # 읽기만 한다. 세션을 읽기 전용으로 고정한다.
        cur.execute("SET SESSION TRANSACTION READ ONLY")
    try:
        df = load_frame(conn, 2025)
        ref_df = load_frame(conn, 2021)
        dem = dementia_undercount(conn, df["기관코드"])
    finally:
        conn.close()
    res = analyze(df)
    res["치매전담실"] = dem
    ref = analyze(ref_df)
    figs = [_plot_box(df, "요양보호사당정원", "요양보호사 1명당 정원", "요양원_인력등급_요양보호사.png", res["대상수"]),
            _plot_box(df, "간호인력당정원", "간호 인력 1명당 정원", "요양원_인력등급_간호인력.png", res["대상수"])]
    text = render_report(res, ref=ref, figures=figs)
    print(text)
    RESULT_DIR.mkdir(exist_ok=True)
    (RESULT_DIR / "요양원_인력등급분석.md").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
