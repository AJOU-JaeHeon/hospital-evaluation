"""다차원 임상 역량 · CRITIC 결합가중치 · 비선형 거리감쇠 · 절대이상해 TOPSIS 의사결정 엔진(엔진 A v2).

수리적 근거와 논문 출처는 `설계/07_의사결정_수리설계.md`에 정의되어 있다.
- 순서형 등급 수치화: 최고등급 정규화 Ridit (Bross, 1958)
- 수술·중환자 안전 3축 결측 보정: 경험적 베이즈 축소 (Dimick, Staiger & Birkmeyer, 2010)
- 지리적 접근성: 질환군별 비선형 로지스틱-멱 거리 감쇠 (감쇠 이론: Wang, 2012; Luo & Qi, 2009 / 국내 기준: Jang et al., 2021; Choi et al., 2021; Jeong et al., 2023)
- 객관·주관 결합 가중치: CRITIC (Diakoulaki et al., 1995) × 사용자 선호 (Ma, Fan & Huang, 1999)
- 순위 역전 차단 TOPSIS: 절대 도메인 정규화 + 고정 가상 이상해 (Hwang & Yoon, 1981; García-Cascales & Lamata, 2012)
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from db import load_sql, query
from 앱.질의 import MODEL_VERSION

# 임상 영역 4축(병원 상세 요약용; 약제 처방 지표 07·08·09·23과 요양병원 10 제외)
CLINICAL_DOMAINS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("암", ("12", "13", "14", "15")),
    ("심뇌혈관", ("01", "06")),
    ("수술·중환자", ("05", "19", "20", "21")),
    ("호흡기·만성", ("03", "16", "17", "18", "24")),
)

SAFETY_ITEMS: tuple[str, ...] = ("05", "19", "21")  # 수술부위 감염예방 항생제, 중환자실, 마취
EB_SHRINK_K: float = 1.0  # 경험적 베이즈 가상 사전 관측 상수 k=1
DISTANCE_DECAY_POWER: float = 1.5  # 로지스틱-멱 거리 감쇠 지수 p=1.5 (근거리 완만·장거리 꼬리 변별 균형)
KEY_EQUIP_CODES: tuple[str, ...] = ("B108", "B301", "B201", "B403", "B404", "B407")
NURSE_RANK_ORDER: tuple[str, ...] = ("7", "6", "5", "4", "3", "2", "1", "A", "S")  # 최하 -> 최상

# Donabedian(1988) + 공간 접근성 기반 상호 독립 4축
WEIGHT_KEYS: tuple[str, ...] = ("임상", "인력", "시설", "거리")
SUB_FEATURE_KEYS: tuple[str, ...] = ("선택질환", "수술안전", "필수과목", "관련전문의", "핵심장비", "간호등급")

PRESETS: dict[str, dict[str, Any]] = {
    "balanced": {
        "이름": "균형 추천",
        "설명": "임상·안전, 전문 인력, 시설·간호, 거리 접근성을 고르게 반영",
        "가중치": {"임상": 0.30, "인력": 0.20, "시설": 0.20, "거리": 0.30},
    },
    "clinical": {
        "이름": "임상·안전 우선",
        "설명": "거리가 다소 멀어도 공식 평가·수술·중환자 안전 역량을 최우선",
        "가중치": {"임상": 0.45, "인력": 0.25, "시설": 0.20, "거리": 0.10},
    },
    "distance": {
        "이름": "가까운 거리 우선",
        "설명": "골든타임·통원 부담을 줄이면서 우수 병원을 선택",
        "가중치": {"임상": 0.25, "인력": 0.15, "시설": 0.10, "거리": 0.50},
    },
    "infra": {
        "이름": "전문의·장비·간호 우선",
        "설명": "질환 필수 전문의·고가장비·입원 간호등급 인프라를 중시",
        "가중치": {"임상": 0.20, "인력": 0.35, "시설": 0.30, "거리": 0.15},
    },
}

# 질환군별 비선형 거리 감쇠 반감 거리 d0(km) (설계/07_의사결정_수리설계.md 3.5절)
_EMERGENCY_ITEMS = {"01", "06", "18", "19", "20"}  # 응급·급성기·중환자 (30km)
_PLANNED_ITEMS = {"12", "13", "14", "15", "05", "21", "04", "22", "10"}  # 계획 수술·암·입원 (80km)
_CHRONIC_ITEMS = {"03", "16", "17", "24"}  # 외래·만성·반복 통원 (15km)

_CANDIDATE_SQL = load_sql("질의/웹_역량후보.sql")
_MAX_POOL = 350


def distance_regime(item_code: str) -> tuple[str, float]:
    """평가항목 코드에 대응하는 (질환군명, 반감거리 d0_km)을 반환한다."""
    if item_code in _EMERGENCY_ITEMS:
        return ("응급·급성기·중환자", 30.0)
    if item_code in _PLANNED_ITEMS:
        return ("계획 수술·암·입원", 80.0)
    if item_code in _CHRONIC_ITEMS:
        return ("외래·만성·반복 통원", 15.0)
    return ("일반 평가항목", 50.0)


def distance_decay_score(dist_km: float, d0: float, power: float = DISTANCE_DECAY_POWER) -> float:
    """로지스틱-멱 거리 감쇠 점수 u_dist(d) = 100 / (1 + (d / d0)^p), 범위 (0, 100]."""
    d = max(0.0, float(dist_km))
    if d0 <= 0:
        return 0.0
    return 100.0 / (1.0 + (d / d0) ** power)


def grade_to_score(kind: str | None, grade: int | None) -> float | None:
    """병원 상세 4축 요약용 단순 등급 점수(1~5, 천식 양호 -> 0~100). 등급제외·없음은 None."""
    if kind == "양호":
        return 100.0
    if kind == "등급" and grade is not None:
        return {1: 100.0, 2: 75.0, 3: 50.0, 4: 25.0, 5: 0.0}.get(int(grade))
    return None


def compute_normalized_ridit(counts_worst_to_best: list[tuple[Any, int]]) -> tuple[dict[Any, float], float]:
    """Bross(1958) Ridit을 최상위 등급 기준 100점으로 정규화한 점수표와 가중 평균을 반환한다.

    counts_worst_to_best: [(등급라벨, 기관수), ...] (최하위 등급 -> 최상위 등급 오름차순).
    """
    valid = [(lbl, int(n)) for lbl, n in counts_worst_to_best if int(n) > 0]
    total = sum(n for _, n in valid)
    if total <= 0:
        return {}, 50.0
    cum = 0.0
    raw: dict[Any, float] = {}
    for lbl, n in valid:
        raw[lbl] = (cum + 0.5 * n) / total
        cum += n
    r_top = max(raw.values())
    norm = {lbl: 100.0 * val / r_top for lbl, val in raw.items()}
    mean_val = sum(norm[lbl] * n for lbl, n in valid) / total
    return norm, mean_val


def empirical_bayes_safety(observed_scores: list[float], prior_mean: float, k: float = EB_SHRINK_K) -> float:
    """Dimick et al.(2010) 경험적 베이즈 축소로 안전 3축 점수를 보정한다."""
    n = len(observed_scores)
    return (sum(observed_scores) + k * prior_mean) / (n + k)


def compute_critic_weights(matrix: np.ndarray) -> np.ndarray:
    """Diakoulaki et al.(1995) CRITIC 객관적 가중치 산출.

    matrix: (N, K) 0~100 스케일 결정행렬.
    표준편차(대조 강도) × 비상관도 합(상충성)으로 정보량 C_j를 구해 정규화한다.
    """
    k_cols = matrix.shape[1]
    if k_cols == 0:
        return np.array([], dtype=float)
    if matrix.shape[0] < 2:
        return np.full(k_cols, 1.0 / k_cols, dtype=float)
    stds = np.std(matrix, axis=0, ddof=1)
    corr = np.eye(k_cols, dtype=float)
    for i in range(k_cols):
        for j in range(i + 1, k_cols):
            if stds[i] > 1e-9 and stds[j] > 1e-9:
                val = float(np.corrcoef(matrix[:, i], matrix[:, j])[0, 1])
                c = 0.0 if math.isnan(val) else max(-1.0, min(1.0, val))
            else:
                c = 0.0
            corr[i, j] = c
            corr[j, i] = c
    info = stds * np.sum(1.0 - corr, axis=1)
    total = float(np.sum(info))
    if total <= 1e-12:
        return np.full(k_cols, 1.0 / k_cols, dtype=float)
    return info / total


def combine_weights(obj_w: np.ndarray, sub_w: np.ndarray) -> np.ndarray:
    """Ma, Fan & Huang(1999) 통합 원칙에 따른 객관·주관 곱셈 결합 가중치 정규화."""
    prod = obj_w * sub_w
    total = float(np.sum(prod))
    if total <= 1e-12:
        sub_sum = float(np.sum(sub_w))
        return sub_w / sub_sum if sub_sum > 0 else np.full(len(sub_w), 1.0 / len(sub_w), dtype=float)
    return prod / total


def normalize_weights(weights: dict[str, float] | None) -> dict[str, float]:
    """4개 독립 축 주관 가중치를 합이 1.0이 되도록 정규화한다. 음수·0합은 오류."""
    raw = PRESETS["balanced"]["가중치"] if weights is None else weights
    parsed = {}
    for k in WEIGHT_KEYS:
        val = float(raw.get(k, 0.0))
        if not math.isfinite(val) or val < 0:
            raise ValueError(f"가중치 {k}는 0 이상의 유한한 수여야 합니다")
        parsed[k] = val
    total = sum(parsed.values())
    if total <= 0:
        raise ValueError("가중치 합은 0보다 커야 합니다")
    return {k: parsed[k] / total for k in WEIGHT_KEYS}


def compute_absolute_topsis(
    matrix_0_100: np.ndarray,
    weights: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """절대 도메인 정규화 + 고정 가상 이상해 TOPSIS (García-Cascales & Lamata, 2012).

    모든 열은 [0, 100] 이익 기준이다.
    - r_ij = x_ij / 100, v_ij = w_j * r_ij
    - A+ = w, A- = 0 (후보 집합 변동과 무관하게 고정 -> 순위 역전 0%)
    반환: (근접도 C* 0~100, 이상해 거리 d+, 반이상해 거리 d-).
    """
    if len(matrix_0_100) == 0:
        empty = np.array([], dtype=float)
        return empty, empty, empty
    normed = np.clip(matrix_0_100, 0.0, 100.0) / 100.0
    weighted = normed * weights
    d_plus = np.linalg.norm(weighted - weights, axis=1)
    d_minus = np.linalg.norm(weighted, axis=1)
    denom = d_plus + d_minus
    scores = np.where(denom <= 1e-12, 50.0, 100.0 * d_minus / denom)
    return scores, d_plus, d_minus


def hospital_domain_profile(conn, hospital_key: str) -> list[dict[str, Any]]:
    """병원 한 곳의 4개 임상 영역별 역량 프로파일을 계산한다."""
    rows = query(
        conn,
        "SELECT 항목코드, 결과구분, 등급 FROM 병원_평가 WHERE 병원키 = %s",
        (hospital_key,),
    )
    scores: dict[str, float] = {}
    top_flags: dict[str, bool] = {}
    for r in rows:
        sc = grade_to_score(r["결과구분"], r["등급"])
        if sc is not None:
            scores[r["항목코드"]] = sc
            top_flags[r["항목코드"]] = (r["결과구분"] == "등급" and int(r["등급"]) == 1) or (
                r["항목코드"] == "16" and r["결과구분"] == "양호"
            )
    profile = []
    for name, codes in CLINICAL_DOMAINS:
        obs = [scores[c] for c in codes if c in scores]
        top_cnt = sum(1 for c in codes if top_flags.get(c))
        profile.append({
            "영역": name,
            "전체항목수": len(codes),
            "평가보유수": len(obs),
            "일등급수": top_cnt,
            "점수": round(sum(obs) / len(obs), 1) if obs else None,
        })
    return profile


def _load_distribution_tables(conn, item_code: str) -> tuple[dict[int, float], dict[str, dict[int, float]], float, dict[str, float], float]:
    """DB 전국 분포에서 선택질환·안전3축·간호등급의 정규화 Ridit 표와 사전평균을 계산한다."""
    target_items = tuple(dict.fromkeys((item_code, *SAFETY_ITEMS)))
    marks = ", ".join(["%s"] * len(target_items))
    grade_counts: dict[str, dict[int, int]] = {c: {} for c in target_items}
    for r in query(
        conn,
        f"SELECT 항목코드, 등급, COUNT(*) AS n FROM 병원_평가 "
        f"WHERE 항목코드 IN ({marks}) AND 결과구분 = '등급' AND 등급 IS NOT NULL "
        f"GROUP BY 항목코드, 등급",
        list(target_items),
    ):
        grade_counts[r["항목코드"]][int(r["등급"])] = int(r["n"])

    def build_item_ridit(code: str) -> tuple[dict[int, float], float | None]:
        cmap = grade_counts.get(code, {})
        if not cmap:
            return {}, None
        ordered = [(g, cmap[g]) for g in (5, 4, 3, 2, 1) if g in cmap]
        return compute_normalized_ridit(ordered)

    item_ridit, _ = build_item_ridit(item_code)
    safety_ridits: dict[str, dict[int, float]] = {}
    safety_means: list[float] = []
    for s in SAFETY_ITEMS:
        rmap, rmean = build_item_ridit(s)
        safety_ridits[s] = rmap
        if rmean is not None:
            safety_means.append(rmean)
    safety_prior = sum(safety_means) / len(safety_means) if safety_means else 50.0

    # 입원 간호등급(유형 01·05) 병원별 최고등급 기준 전국 정규화 Ridit
    rank_idx = {g: i for i, g in enumerate(NURSE_RANK_ORDER)}
    best_by_hosp: dict[str, str] = {}
    for r in query(conn, "SELECT 병원키, 등급 FROM 병원_간호등급 WHERE 유형코드 IN ('01', '05')"):
        g = str(r["등급"])
        if g in rank_idx:
            k = r["병원키"]
            if k not in best_by_hosp or rank_idx[g] > rank_idx[best_by_hosp[k]]:
                best_by_hosp[k] = g
    nurse_counts: dict[str, int] = {}
    for g in best_by_hosp.values():
        nurse_counts[g] = nurse_counts.get(g, 0) + 1
    nurse_ordered = [(g, nurse_counts[g]) for g in NURSE_RANK_ORDER if g in nurse_counts]
    nurse_ridit, nurse_mean = compute_normalized_ridit(nurse_ordered)
    if not nurse_ridit:
        nurse_mean = 50.0

    return item_ridit, safety_ridits, safety_prior, nurse_ridit, nurse_mean


def _batch_details(conn, item_code: str, keys: list[str]) -> tuple[dict, dict, dict, dict, set[str]]:
    """후보 병원들의 안전등급·진료과목·장비·간호등급을 4개 배치 질의로 읽는다."""
    marks = ", ".join(["%s"] * len(keys))
    safety_grades: dict[str, dict[str, int]] = {}
    for r in query(
        conn,
        f"SELECT 병원키, 항목코드, 등급 FROM 병원_평가 "
        f"WHERE 병원키 IN ({marks}) AND 항목코드 IN ('05', '19', '21') AND 결과구분 = '등급' AND 등급 IS NOT NULL",
        keys,
    ):
        safety_grades.setdefault(r["병원키"], {})[r["항목코드"]] = int(r["등급"])

    req_depts = {r["과목코드"] for r in query(conn, "SELECT 과목코드 FROM 평가항목_필요과목 WHERE 항목코드 = %s", (item_code,))}

    h_depts: dict[str, dict[str, int]] = {}
    for r in query(conn, f"SELECT 병원키, 과목코드, 전문의수 FROM 병원_진료과목 WHERE 병원키 IN ({marks})", keys):
        h_depts.setdefault(r["병원키"], {})[r["과목코드"]] = int(r["전문의수"] or 0)

    h_equips: dict[str, dict[str, int]] = {}
    for r in query(conn, f"SELECT 병원키, 장비코드, 대수 FROM 병원_장비 WHERE 병원키 IN ({marks})", keys):
        h_equips.setdefault(r["병원키"], {})[r["장비코드"]] = int(r["대수"] or 0)

    rank_idx = {g: i for i, g in enumerate(NURSE_RANK_ORDER)}
    h_nurse: dict[str, str] = {}
    for r in query(
        conn,
        f"SELECT 병원키, 등급 FROM 병원_간호등급 WHERE 병원키 IN ({marks}) AND 유형코드 IN ('01', '05')",
        keys,
    ):
        g = str(r["등급"])
        if g in rank_idx:
            k = r["병원키"]
            if k not in h_nurse or rank_idx[g] > rank_idx[h_nurse[k]]:
                h_nurse[k] = g

    return safety_grades, h_depts, h_equips, h_nurse, req_depts


def pareto_frontier_keys(rows: list[dict[str, Any]], y_key: str = "종합역량") -> list[str]:
    """(거리_km ↓, y_key ↑) 2축 비지배 해(파레토 최적) 병원키 목록을 거리순으로 반환한다."""
    ordered = sorted(rows, key=lambda r: (r["거리_km"], -r[y_key], r["병원키"]))
    front: list[dict[str, Any]] = []
    for row in ordered:
        if not front or row[y_key] > front[-1][y_key] + 1e-6:
            front.append(row)
    return [r["병원키"] for r in front]


def _pillar_weighted_avg(v6: np.ndarray, w6: np.ndarray, idx_pair: tuple[int, int]) -> float:
    """6차원 세부 지표 중 지정한 2개 축을 CRITIC 내부 가중비율로 합산한다."""
    i, j = idx_pair
    sub_w = w6[i] + w6[j]
    if sub_w <= 1e-12:
        return 0.5 * float(v6[i] + v6[j])
    return float((w6[i] * v6[i] + w6[j] * v6[j]) / sub_w)


def _sensitivity_analysis(
    rows: list[dict[str, Any]],
    matrix: np.ndarray,
    w4_obj: np.ndarray,
    base_sub_weights: dict[str, float],
) -> dict[str, Any]:
    """사용자 주관 가중치 ±20% 섭동 9시나리오의 1위 유지율과 4개 프리셋별 1위 병원을 계산한다."""
    if not rows:
        return {"기준1위": None, "시나리오수": 0, "유지횟수": 0, "안정성_비율": 0.0, "프리셋결과": []}

    def top_row(sub_dict: dict[str, float]) -> dict[str, Any]:
        sub_vec = np.array([sub_dict[k] for k in WEIGHT_KEYS], dtype=float)
        comb = combine_weights(w4_obj, sub_vec)
        sc, _, _ = compute_absolute_topsis(matrix, comb)
        best_idx = int(np.argmax(sc))
        return {
            "병원키": rows[best_idx]["병원키"],
            "병원명": rows[best_idx]["병원명"],
            "TOPSIS": round(float(sc[best_idx]), 1),
        }

    base_top = top_row(base_sub_weights)
    scenarios = [base_sub_weights]
    for key in WEIGHT_KEYS:
        for factor in (0.8, 1.2):
            mutated = {k: (v * factor if k == key else v) for k, v in base_sub_weights.items()}
            scenarios.append(normalize_weights(mutated))
    kept = sum(1 for w in scenarios if top_row(w)["병원키"] == base_top["병원키"])

    preset_results = []
    for pid, info in PRESETS.items():
        winner = top_row(info["가중치"])
        preset_results.append({"프리셋": pid, "이름": info["이름"], **winner})

    return {
        "기준1위": base_top["병원명"],
        "시나리오수": len(scenarios),
        "유지횟수": kept,
        "안정성_비율": round(100.0 * kept / len(scenarios), 1),
        "프리셋결과": preset_results,
    }


def _build_blindspot_notice(
    evaluated: list[dict[str, Any]],
    pool_all: list[dict[str, Any]],
    *,
    scope: str,
    exclude_big5: bool,
    d0_km: float,
) -> dict[str, Any] | None:
    """1등급만 조회 시 생활권 반경(d0_km) 내 1등급 기관이 없으면 사각지대 안내와 가까운 대안을 반환한다."""
    if scope != "top" or not evaluated:
        return None
    nearest_top = min(evaluated, key=lambda r: (r["거리_km"], r["병원키"]))
    if nearest_top["거리_km"] <= d0_km:
        return None

    closer = [
        c for c in pool_all
        if float(c["거리_km"]) < nearest_top["거리_km"]
        and not (exclude_big5 and c["빅5여부"])
        and c["결과구분"] == "등급"
        and c["등급"] is not None
    ]
    within_d0 = [c for c in closer if float(c["거리_km"]) <= d0_km]
    local_pool = within_d0 or closer
    best_local = (
        min(local_pool, key=lambda c: (int(c["등급"]), float(c["거리_km"]), c["병원키"]))
        if local_pool
        else None
    )

    local_info = None
    if best_local is not None:
        local_info = {
            "병원키": best_local["병원키"],
            "병원명": best_local["병원명"],
            "시도명": best_local["시도명"],
            "시군구명": best_local["시군구명"],
            "등급": int(best_local["등급"]),
            "거리_km": round(float(best_local["거리_km"]), 1),
        }

    msg = (
        f"생활권 기준({d0_km:.0f}km) 안에 1등급 병원이 없어 가장 가까운 1등급인 "
        f"{nearest_top['병원명']}({nearest_top['거리_km']:.1f}km)을 포함해 비교했습니다."
    )
    if local_info is not None:
        msg += (
            f" 가까운 기관은 ‘전체 등급’ 보기에서 확인할 수 있습니다"
            f"(가까운 대안: {local_info['병원명']} {local_info['등급']}등급, {local_info['거리_km']:.1f}km)."
        )
    else:
        msg += " 가까운 기관이 있는지 ‘전체 등급’ 보기에서 함께 확인해 보세요."

    return {
        "생활권기준_km": d0_km,
        "최단일등급_km": nearest_top["거리_km"],
        "최단일등급_병원명": nearest_top["병원명"],
        "가까운대안": local_info,
        "안내문구": msg,
    }


def _extract_feature_row(
    c: dict[str, Any],
    *,
    item_ridit: dict[int, float],
    safety_ridits: dict[str, dict[int, float]],
    safety_prior: float,
    nurse_ridit: dict[str, float],
    nurse_mean: float,
    safety_grades: dict[str, dict[str, int]],
    h_depts: dict[str, dict[str, int]],
    h_equips: dict[str, dict[str, int]],
    h_nurse: dict[str, str],
    req_depts: set[str],
    bench_spec: float,
    bench_eq: float,
    bench_depts: float,
    d0: float,
) -> tuple[np.ndarray, float, dict[str, Any]]:
    """단일 병원의 6차원 역량 벡터(0~100), 거리 감쇠 점수(0~100), 세부 통계를 산출한다."""
    k = c["병원키"]
    sg = safety_grades.get(k, {})
    dm = h_depts.get(k, {})
    em = h_equips.get(k, {})

    # 1) 선택 질환 공식 등급 -> 최고등급 정규화 Ridit
    if c["결과구분"] == "양호":
        x_item = 100.0
    elif c["결과구분"] == "등급" and c["등급"] is not None:
        x_item = item_ridit.get(int(c["등급"]), grade_to_score(c["결과구분"], c["등급"]) or 0.0)
    else:
        x_item = 0.0

    # 2) 수술·중환자 안전 3축 -> 경험적 베이즈 축소
    obs_safety = [
        safety_ridits[s].get(sg[s], grade_to_score("등급", sg[s]) or 0.0)
        for s in SAFETY_ITEMS if s in sg
    ]
    x_safe = empirical_bayes_safety(obs_safety, safety_prior, EB_SHRINK_K)

    # 3) 필수 과목 충족률 & 4) 관련 전문의 로그 포화
    if req_depts:
        dept_met = sum(1 for d in req_depts if dm.get(d, 0) > 0)
        x_reqd = 100.0 * dept_met / len(req_depts)
        spec_cnt = sum(dm.get(d, 0) for d in req_depts)
    else:
        dept_met = sum(1 for v in dm.values() if v > 0)
        x_reqd = 100.0 * min(1.0, dept_met / bench_depts)
        spec_cnt = sum(dm.values())
    x_spec = 100.0 * min(1.0, math.log1p(spec_cnt) / math.log1p(bench_spec))

    # 5) 핵심 고가장비 6종 로그 포화
    key_eq_cnt = sum(em.get(q, 0) for q in KEY_EQUIP_CODES)
    x_eq = 100.0 * min(1.0, math.log1p(key_eq_cnt) / math.log1p(bench_eq))

    # 6) 입원 간호등급 정규화 Ridit (병상 보유 미신고=0.0, 무병상 외래전용=전국 중립평균)
    nurse_grade = h_nurse.get(k)
    beds = int(c.get("총병상수") or 0)
    if nurse_grade is not None:
        x_nurse = nurse_ridit.get(nurse_grade, nurse_mean)
        nurse_status = f"{nurse_grade}등급"
    elif beds > 0:
        x_nurse = 0.0
        nurse_status = "미신고(입원병상 보유)"
    else:
        x_nurse = nurse_mean
        nurse_status = "비대상(외래전용)"

    u_dist = distance_decay_score(float(c["거리_km"]), d0)
    v6 = np.array([x_item, x_safe, x_reqd, x_spec, x_eq, x_nurse], dtype=float)
    stats = {
        "선택질환": round(x_item, 1),
        "수술안전": round(x_safe, 1),
        "안전보유수": len(obs_safety),
        "필요과목_충족": dept_met,
        "필요과목_전체": len(req_depts) if req_depts else None,
        "관련전문의수": spec_cnt,
        "핵심장비대수": key_eq_cnt,
        "간호등급": nurse_grade,
        "간호상태": nurse_status,
        "간호점수": round(x_nurse, 1),
        "거리접근성": round(u_dist, 1),
    }
    return v6, u_dist, stats


def recommend_hospitals(
    conn,
    item_code: str,
    *,
    sggu_code: str | None = None,
    point: tuple[float, float] | None = None,
    weights: dict[str, float] | None = None,
    scope: str = "top",
    exclude_big5: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    """CRITIC 결합가중치 + 정규화 Ridit + 베이즈 안전축소 + 질환별 거리감쇠 + 절대이상해 TOPSIS 추천."""
    if (sggu_code is None) == (point is None):
        raise ValueError("시군구 또는 좌표 중 하나만 지정해야 합니다")
    if scope not in ("top", "all"):
        raise ValueError("등급 범위는 top 또는 all이어야 합니다")

    sub_w_dict = normalize_weights(weights)
    item_rows = query(conn, "SELECT 항목코드, 항목명 FROM 평가항목 WHERE 항목코드 = %s", (item_code,))
    if not item_rows:
        raise ValueError("알 수 없는 평가항목입니다")
    item_name = item_rows[0]["항목명"]
    regime_name, d0_km = distance_regime(item_code)

    origin_label = "내 위치"
    if sggu_code is not None:
        sggu_rows = query(
            conn,
            "SELECT g.시군구명, s.시도명, g.대표위도, g.대표경도 "
            "FROM 시군구 g JOIN 시도 s ON s.시도코드 = g.시도코드 WHERE g.시군구코드 = %s",
            (sggu_code,),
        )
        if not sggu_rows or sggu_rows[0]["대표위도"] is None:
            raise ValueError("선택한 시군구의 대표 위치를 찾지 못했습니다")
        sido_n, sggu_n = sggu_rows[0]["시도명"], sggu_rows[0]["시군구명"]
        origin_label = sggu_n if sggu_n.startswith(sido_n) else f"{sido_n} {sggu_n}"

    base_params = {
        "항목코드": item_code,
        "시군구코드": sggu_code,
        "lat": None if point is None else float(point[0]),
        "lon": None if point is None else float(point[1]),
        "모델버전": MODEL_VERSION,
        "후보한도": _MAX_POOL,
    }
    # 고정 평가 풀(scope='all', 빅5 포함; 350곳 초과 항목은 근접 350곳+빅5)에서 CRITIC 가중치와 벤치마크를 1회 산출 -> 토글 시 순위 역전 방지
    pool_all = query(conn, _CANDIDATE_SQL, {**base_params, "등급범위": "all"})
    if not pool_all:
        return {
            "항목코드": item_code, "항목명": item_name, "기준위치": origin_label,
            "가중치": sub_w_dict, "비교기준": "서울 빅5", "가장가까운빅5_km": None,
            "전체후보수": 0, "파레토수": 0, "파레토": [], "추천목록": [], "산점도": [],
            "민감도": _sensitivity_analysis([], np.empty((0, 4)), np.full(4, 0.25), sub_w_dict),
            "빅5기준값": None, "모델근거": None, "사각지대안내": None,
        }

    # 대규모 항목(천식·혈액투석·폐렴 등 N>350)에서 scope='top'일 때는 1등급·양호 전용 풀도 보강 조회
    if scope == "top" and len(pool_all) >= _MAX_POOL:
        pool_target = query(conn, _CANDIDATE_SQL, {**base_params, "등급범위": "top"})
    else:
        pool_target = pool_all

    all_keys = list(dict.fromkeys([c["병원키"] for c in pool_all] + [c["병원키"] for c in pool_target]))
    item_ridit, safety_ridits, safety_prior, nurse_ridit, nurse_mean = _load_distribution_tables(conn, item_code)
    safety_grades, h_depts, h_equips, h_nurse, req_depts = _batch_details(conn, item_code, all_keys)

    big5_cands = [c for c in pool_all if c["빅5여부"]]
    use_big5 = len(big5_cands) > 0
    ref_group = big5_cands if use_big5 else pool_all
    ref_label = "서울 빅5" if use_big5 else "평가 상위 기준"

    # 벤치마크(빅5 중앙값; 빅5 미평가 항목은 전체 모수 상위 10%)
    ref_specs = []
    ref_eqs = []
    ref_dept_cnts = []
    for c in ref_group:
        dm = h_depts.get(c["병원키"], {})
        em = h_equips.get(c["병원키"], {})
        ref_specs.append(sum(dm.get(d, 0) for d in req_depts) if req_depts else sum(dm.values()))
        ref_eqs.append(sum(em.get(q, 0) for q in KEY_EQUIP_CODES))
        ref_dept_cnts.append(sum(1 for v in dm.values() if v > 0))
    pct = 50 if use_big5 else 90
    bench_spec = max(float(np.percentile(ref_specs, pct)), 1.0)
    bench_eq = max(float(np.percentile(ref_eqs, pct)), 1.0)
    bench_depts = max(float(np.percentile(ref_dept_cnts, pct)), 1.0)
    nearest_big5_km = min((float(c["거리_km"]) for c in big5_cands), default=None)

    # 1단계: 고정 모수(pool_all) 특징 추출 -> 6축 CRITIC 가중치 & 4축 CRITIC 객관 가중치 산출
    feat_cache: dict[str, tuple[np.ndarray, float, dict[str, Any]]] = {}
    for c in pool_all:
        feat_cache[c["병원키"]] = _extract_feature_row(
            c,
            item_ridit=item_ridit, safety_ridits=safety_ridits, safety_prior=safety_prior,
            nurse_ridit=nurse_ridit, nurse_mean=nurse_mean,
            safety_grades=safety_grades, h_depts=h_depts, h_equips=h_equips, h_nurse=h_nurse,
            req_depts=req_depts, bench_spec=bench_spec, bench_eq=bench_eq, bench_depts=bench_depts,
            d0=d0_km,
        )

    M6_all = np.vstack([feat_cache[c["병원키"]][0] for c in pool_all])
    w6_critic = compute_critic_weights(M6_all)

    M4_all = np.array([
        [
            _pillar_weighted_avg(feat_cache[c["병원키"]][0], w6_critic, (0, 1)),
            _pillar_weighted_avg(feat_cache[c["병원키"]][0], w6_critic, (2, 3)),
            _pillar_weighted_avg(feat_cache[c["병원키"]][0], w6_critic, (4, 5)),
            feat_cache[c["병원키"]][1],
        ]
        for c in pool_all
    ], dtype=float)
    w4_obj = compute_critic_weights(M4_all)
    sub_vec = np.array([sub_w_dict[k] for k in WEIGHT_KEYS], dtype=float)
    w4_comb = combine_weights(w4_obj, sub_vec)

    # 기준점 벡터(서울 빅5 평균 또는 상위 10%) 및 기준 종합역량 평균
    if use_big5:
        ref_v6 = np.mean([feat_cache[c["병원키"]][0] for c in big5_cands], axis=0)
    else:
        ref_v6 = np.percentile(M6_all, 90, axis=0)
    ref_capability = round(float(np.dot(ref_v6, w6_critic)), 1)

    # 2단계: 대상 후보 평가(scope / exclude_big5 필터링; 가중치·기준점은 불변!)
    evaluated: list[dict[str, Any]] = []
    for c in pool_target:
        is_top = (c["결과구분"] == "등급" and int(c["등급"]) == 1) or (item_code == "16" and c["결과구분"] == "양호")
        if scope == "top" and not is_top:
            continue
        if exclude_big5 and c["빅5여부"]:
            continue

        k = c["병원키"]
        if k not in feat_cache:
            feat_cache[k] = _extract_feature_row(
                c,
                item_ridit=item_ridit, safety_ridits=safety_ridits, safety_prior=safety_prior,
                nurse_ridit=nurse_ridit, nurse_mean=nurse_mean,
                safety_grades=safety_grades, h_depts=h_depts, h_equips=h_equips, h_nurse=h_nurse,
                req_depts=req_depts, bench_spec=bench_spec, bench_eq=bench_eq, bench_depts=bench_depts,
                d0=d0_km,
            )
        v6, u_dist, st = feat_cache[k]
        clin = _pillar_weighted_avg(v6, w6_critic, (0, 1))
        staff = _pillar_weighted_avg(v6, w6_critic, (2, 3))
        infra = _pillar_weighted_avg(v6, w6_critic, (4, 5))
        capability = float(np.dot(v6, w6_critic))

        # CRITIC 가중 유클리드 빅5 프로파일 유사도 (TOPSIS와 분리된 독립 진단 지표)
        diff_norm = (v6 - ref_v6) / 100.0
        w_dist = math.sqrt(float(np.sum(w6_critic * (diff_norm ** 2))))
        sim = 100.0 * max(0.0, 1.0 - w_dist)

        closest_twin = None
        if use_big5 and not c["빅5여부"]:
            best_b5 = min(
                big5_cands,
                key=lambda b: float(np.sum(w6_critic * (((v6 - feat_cache[b["병원키"]][0]) / 100.0) ** 2))),
            )
            closest_twin = best_b5["병원명"]

        dist_km = round(float(c["거리_km"]), 1)
        saving = None if nearest_big5_km is None else round(max(0.0, nearest_big5_km - float(c["거리_km"])), 1)
        evaluated.append({
            "병원키": k,
            "병원명": c["병원명"],
            "종별명": c["종별명"],
            "시도명": c["시도명"],
            "시군구명": c["시군구명"],
            "주소": c["주소"],
            "전화번호": c["전화번호"],
            "결과구분": c["결과구분"],
            "등급": int(c["등급"]) if c["등급"] is not None else None,
            "빅5여부": bool(c["빅5여부"]),
            "거리_km": dist_km,
            "절약거리_km": saving,
            "임상점수": round(clin, 1),
            "인력점수": round(staff, 1),
            "시설점수": round(infra, 1),
            "거리접근성": round(u_dist, 1),
            "종합역량": round(capability, 1),
            "빅5유사도": round(sim, 1),
            "가장닮은빅5": closest_twin,
            "축소점수": None if c["축소점수"] is None else round(float(c["축소점수"]), 2),
            "숨은우수여부": bool(c["숨은우수여부"]) if c["숨은우수여부"] is not None else False,
            "세부역량": st,
        })

    model_rationale = {
        "질환군": regime_name,
        "반감거리_km": d0_km,
        "감쇠지수_p": DISTANCE_DECAY_POWER,
        "안전사전평균": round(safety_prior, 1),
        "축소상수_k": EB_SHRINK_K,
        "간호중립평균": round(nurse_mean, 1),
        "모수크기": len(pool_all),
        "세부CRITIC가중치": {k: round(float(v), 3) for k, v in zip(SUB_FEATURE_KEYS, w6_critic)},
        "상위객관가중치": {k: round(float(v), 3) for k, v in zip(WEIGHT_KEYS, w4_obj)},
        "주관가중치": {k: round(float(sub_w_dict[k]), 3) for k in WEIGHT_KEYS},
        "결합가중치": {k: round(float(v), 3) for k, v in zip(WEIGHT_KEYS, w4_comb)},
        "등급Ridit표": {str(g): round(float(v), 1) for g, v in sorted(item_ridit.items())},
    }

    if not evaluated:
        return {
            "항목코드": item_code, "항목명": item_name, "기준위치": origin_label,
            "가중치": model_rationale["결합가중치"], "비교기준": ref_label,
            "가장가까운빅5_km": None if nearest_big5_km is None else round(nearest_big5_km, 1),
            "전체후보수": 0, "파레토수": 0, "파레토": [], "추천목록": [], "산점도": [],
            "민감도": _sensitivity_analysis([], np.empty((0, 4)), w4_obj, sub_w_dict),
            "빅5기준값": None, "모델근거": model_rationale, "사각지대안내": None,
        }

    # 3단계: 절대 이상해 고정 TOPSIS + 파레토 프론티어 + ±20% 민감도
    M = np.array([[r["임상점수"], r["인력점수"], r["시설점수"], r["거리접근성"]] for r in evaluated], dtype=float)
    topsis_scores, d_plus, d_minus = compute_absolute_topsis(M, w4_comb)
    pareto_keys = set(pareto_frontier_keys(evaluated, y_key="종합역량"))

    for r, sc, dp, dm_val in zip(evaluated, topsis_scores, d_plus, d_minus):
        r["TOPSIS"] = round(float(sc), 1)
        r["이상해거리_d_plus"] = round(float(dp), 4)
        r["반이상해거리_d_minus"] = round(float(dm_val), 4)
        r["파레토최적"] = r["병원키"] in pareto_keys

    ranked = sorted(evaluated, key=lambda r: (-r["TOPSIS"], r["거리_km"], r["병원키"]))
    for idx, r in enumerate(ranked, 1):
        r["순위"] = idx

    pareto_list = sorted([r for r in ranked if r["파레토최적"]], key=lambda r: (r["거리_km"], -r["종합역량"]))
    sensitivity = _sensitivity_analysis(evaluated, M, w4_obj, sub_w_dict)
    blindspot_notice = _build_blindspot_notice(
        evaluated,
        pool_all,
        scope=scope,
        exclude_big5=exclude_big5,
        d0_km=d0_km,
    )

    # 산점도 점(상위 limit + 파레토 + 빅5 + 거리순 80곳)
    keep_scatter = {r["병원키"] for r in ranked[:limit]} | pareto_keys | {r["병원키"] for r in evaluated if r["빅5여부"]}
    for r in sorted(evaluated, key=lambda x: x["거리_km"])[:80]:
        keep_scatter.add(r["병원키"])
    scatter = [
        {
            "병원키": r["병원키"], "병원명": r["병원명"], "시도명": r["시도명"],
            "거리_km": r["거리_km"], "종합역량": r["종합역량"], "빅5유사도": r["빅5유사도"], "TOPSIS": r["TOPSIS"],
            "순위": r["순위"], "파레토최적": r["파레토최적"], "빅5여부": r["빅5여부"],
            "등급": r["등급"], "결과구분": r["결과구분"],
        }
        for r in evaluated if r["병원키"] in keep_scatter
    ]

    return {
        "항목코드": item_code,
        "항목명": item_name,
        "기준위치": origin_label,
        "가중치": model_rationale["결합가중치"],
        "비교기준": ref_label,
        "가장가까운빅5_km": None if nearest_big5_km is None else round(nearest_big5_km, 1),
        "전체후보수": len(evaluated),
        "파레토수": len(pareto_list),
        "파레토": pareto_list,
        "추천목록": ranked[:limit],
        "산점도": scatter,
        "민감도": sensitivity,
        "빅5기준값": {
            "기준명": ref_label,
            "기준역량_평균": ref_capability,
            "관련전문의_중앙값": int(round(bench_spec)),
            "핵심장비_중앙값": int(round(bench_eq)),
            "수술안전_평균": round(float(ref_v6[1]), 1),
            "간호점수_평균": round(float(ref_v6[5]), 1),
            "필요과목_전체": len(req_depts) if req_depts else None,
        },
        "모델근거": model_rationale,
        "사각지대안내": blindspot_notice,
    }
