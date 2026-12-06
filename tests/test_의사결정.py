"""엔진 A v2(정규화 Ridit · 베이즈 안전축소 · 질환별 거리감쇠 · CRITIC 결합가중치 · 절대이상해 TOPSIS) 단위·API 시험."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from 앱.의사결정 import (
    DISTANCE_DECAY_POWER,
    _build_blindspot_notice,
    combine_weights,
    compute_absolute_topsis,
    compute_critic_weights,
    compute_normalized_ridit,
    distance_decay_score,
    distance_regime,
    empirical_bayes_safety,
    grade_to_score,
    hospital_domain_profile,
    normalize_weights,
    pareto_frontier_keys,
    recommend_hospitals,
)


@pytest.fixture
def client(sample_db):
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: sample_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_grade_ridit_eb_and_distance_decay():
    assert grade_to_score("양호", None) == 100.0
    assert grade_to_score("등급", 1) == 100.0
    assert grade_to_score("등급", 3) == 50.0
    assert grade_to_score("등급제외", None) is None

    # Bross(1958) 정규화 Ridit: 최상위 등급은 항상 100.0, 하위 등급은 분포 비대칭 반영
    ridit_rare, _ = compute_normalized_ridit([(5, 10), (4, 20), (3, 30), (2, 30), (1, 10)])
    ridit_common, _ = compute_normalized_ridit([(5, 2), (4, 3), (3, 5), (2, 10), (1, 80)])
    assert ridit_rare[1] == pytest.approx(100.0)
    assert ridit_common[1] == pytest.approx(100.0)
    assert ridit_rare[2] > ridit_common[2]  # 1등급이 희소한 항목의 2등급이 상대 위상이 높다

    # Dimick et al.(2010) 경험적 베이즈 축소: 미평가(0개)는 사전평균 유지, 3개 1등급 > 1개 1등급 > 미평가
    eb3 = empirical_bayes_safety([100.0, 100.0, 100.0], 60.0, k=1.0)
    eb1 = empirical_bayes_safety([100.0], 60.0, k=1.0)
    eb0 = empirical_bayes_safety([], 60.0, k=1.0)
    assert eb3 > eb1 > eb0 == pytest.approx(60.0)

    # 질환군별 로지스틱-멱 거리 감쇠(반감거리 d0=30/80/15km, p=1.5): d=d0에서 정확히 50.0점, 장거리 꼬리 변별 유지
    assert DISTANCE_DECAY_POWER == pytest.approx(1.5)
    assert distance_regime("01")[1] == 30.0
    assert distance_regime("12")[1] == 80.0
    assert distance_regime("16")[1] == 15.0
    assert distance_decay_score(0.0, 30.0) == pytest.approx(100.0)
    assert distance_decay_score(30.0, 30.0) == pytest.approx(50.0)
    assert distance_decay_score(30.0, 80.0) > distance_decay_score(30.0, 30.0) > distance_decay_score(30.0, 15.0)
    assert distance_decay_score(60.0, 15.0) > 10.0
    assert distance_decay_score(60.0, 15.0) - distance_decay_score(280.0, 15.0) > 9.0


def test_blindspot_notice_triggers_only_when_no_top_within_d0():
    top_far = [{"병원키": "T1", "병원명": "원거리일등급", "거리_km": 60.3}]
    pool = [
        {"병원키": "L1", "병원명": "가까운이등급", "시도명": "전남", "시군구명": "무안군", "결과구분": "등급", "등급": 2, "거리_km": 5.2, "빅5여부": 0},
        {"병원키": "L2", "병원명": "더가까운삼등급", "시도명": "전남", "시군구명": "목포시", "결과구분": "등급", "등급": 3, "거리_km": 1.3, "빅5여부": 0},
        {"병원키": "T1", "병원명": "원거리일등급", "시도명": "광주", "시군구명": "동구", "결과구분": "등급", "등급": 1, "거리_km": 60.3, "빅5여부": 0},
    ]
    notice = _build_blindspot_notice(top_far, pool, scope="top", exclude_big5=True, d0_km=15.0)
    assert notice is not None
    assert notice["생활권기준_km"] == 15.0
    assert notice["최단일등급_병원명"] == "원거리일등급"
    assert notice["가까운대안"]["병원명"] == "가까운이등급"
    assert "전체 등급" in notice["안내문구"]

    # 전체 등급 모드이거나 d0 이내에 1등급이 있으면 안내 없음
    assert _build_blindspot_notice(top_far, pool, scope="all", exclude_big5=True, d0_km=15.0) is None
    top_near = [{"병원키": "T0", "병원명": "생활권일등급", "거리_km": 10.0}]
    assert _build_blindspot_notice(top_near, pool, scope="top", exclude_big5=True, d0_km=15.0) is None


def test_critic_and_combined_weights():
    # 열 0: 상수(std=0 -> CRITIC 0), 열 1·2: 완전 공선(corr=1), 열 3: 독립 고분산(가장 높은 비중)
    M = np.array([
        [100.0, 20.0, 20.0, 90.0],
        [100.0, 40.0, 40.0, 10.0],
        [100.0, 60.0, 60.0, 80.0],
        [100.0, 80.0, 80.0, 20.0],
    ])
    w_obj = compute_critic_weights(M)
    assert sum(w_obj) == pytest.approx(1.0)
    assert w_obj[0] == pytest.approx(0.0)
    assert w_obj[3] > w_obj[1]  # 독립 고변별 축이 공선 축보다 높은 가중치

    w_sub = normalize_weights({"임상": 3, "인력": 2, "시설": 1, "거리": 4})
    assert sum(w_sub.values()) == pytest.approx(1.0)
    assert w_sub["거리"] == pytest.approx(0.4)
    w_comb = combine_weights(w_obj, np.array([w_sub["임상"], w_sub["인력"], w_sub["시설"], w_sub["거리"]]))
    assert sum(w_comb) == pytest.approx(1.0)
    assert w_comb[0] == pytest.approx(0.0)

    with pytest.raises(ValueError):
        normalize_weights({"임상": -1, "인력": 1, "시설": 1, "거리": 1})
    with pytest.raises(ValueError):
        normalize_weights({"임상": 0, "인력": 0, "시설": 0, "거리": 0})


def test_absolute_topsis_rank_reversal_free():
    # [임상, 인력, 시설, 거리접근성] 모두 [0, 100] 이익 기준
    w = np.array([0.35, 0.20, 0.20, 0.25])
    M_base = np.array([
        [95.0, 90.0, 85.0, 90.0],  # 후보 1
        [85.0, 80.0, 75.0, 60.0],  # 후보 2
        [50.0, 40.0, 30.0, 20.0],  # 후보 3
    ])
    sc_base, dp_base, dm_base = compute_absolute_topsis(M_base, w)
    assert sc_base[0] > sc_base[1] > sc_base[2]
    assert dp_base[0] < dp_base[2] and dm_base[0] > dm_base[2]

    # 새 극단 후보(가상 빅5 등)를 추가해도 기존 후보 3곳의 점수와 순위가 완전히 불변(순위 역전 0%)
    M_ext = np.vstack([M_base, [[100.0, 100.0, 100.0, 5.0]]])
    sc_ext, _, _ = compute_absolute_topsis(M_ext, w)
    assert np.allclose(sc_ext[:3], sc_base)


def test_pareto_frontier_filters_dominated_hospitals():
    rows = [
        {"병원키": "H1", "거리_km": 10.0, "종합역량": 80.0},
        {"병원키": "H2", "거리_km": 20.0, "종합역량": 75.0},  # H1에 지배됨
        {"병원키": "H3", "거리_km": 30.0, "종합역량": 90.0},
        {"병원키": "H4", "거리_km": 50.0, "종합역량": 88.0},  # H3에 지배됨
        {"병원키": "H5", "거리_km": 100.0, "종합역량": 99.0},
    ]
    assert pareto_frontier_keys(rows) == ["H1", "H3", "H5"]


def test_domain_profile_and_recommend_rank_invariance_on_sample_db(sample_db):
    prof = hospital_domain_profile(sample_db, "A")
    assert [p["영역"] for p in prof] == ["암", "심뇌혈관", "수술·중환자", "호흡기·만성"]
    cancer = next(p for p in prof if p["영역"] == "암")
    assert cancer["평가보유수"] >= 1 and cancer["일등급수"] >= 1 and cancer["점수"] == 100.0

    with_b5 = recommend_hospitals(sample_db, "12", sggu_code="260001", exclude_big5=False)
    assert with_b5["항목코드"] == "12"
    assert with_b5["전체후보수"] >= 2
    assert 1 <= with_b5["파레토수"] <= with_b5["전체후보수"]
    assert with_b5["추천목록"][0]["순위"] == 1
    assert 0.0 <= with_b5["추천목록"][0]["종합역량"] <= 100.0
    assert 0.0 <= with_b5["빅5기준값"]["기준역량_평균"] <= 100.0
    assert with_b5["모델근거"]["반감거리_km"] == 80.0
    assert sum(with_b5["모델근거"]["결합가중치"].values()) == pytest.approx(1.0, abs=0.01)
    assert with_b5["민감도"]["시나리오수"] == 9
    assert len(with_b5["민감도"]["프리셋결과"]) == 4

    # 빅5 제외 vs 포함 전환 시 비빅5 병원들의 TOPSIS 점수·순위가 완전히 불변(순위 역전 0%)
    non_b5 = recommend_hospitals(sample_db, "12", sggu_code="260001", exclude_big5=True)
    assert all(not r["빅5여부"] for r in non_b5["추천목록"])
    assert non_b5["가장가까운빅5_km"] is not None
    in_non_b5 = [(r["병원키"], r["TOPSIS"]) for r in with_b5["추천목록"] if not r["빅5여부"]]
    ex_non_b5 = [(r["병원키"], r["TOPSIS"]) for r in non_b5["추천목록"]]
    assert ex_non_b5 == in_non_b5


def test_recommend_api_endpoint_and_validation(client):
    ok = client.post("/api/recommend", json={
        "항목코드": "12", "시군구코드": "260001",
        "가중치": {"임상": 0.4, "인력": 0.25, "시설": 0.15, "거리": 0.2},
        "빅5제외": True,
    })
    assert ok.status_code == 200 and ok.headers["cache-control"] == "no-store"
    body = ok.json()
    assert body["추천목록"] and body["산점도"] and body["모델근거"] and body["민감도"]["시나리오수"] == 9
    assert body["추천목록"][0]["이상해거리_d_plus"] is not None

    # 좌표 검증 및 좌표 미반사 확인
    bad = client.post("/api/recommend", json={"항목코드": "12", "lat": 95.123, "lon": 127.0})
    assert bad.status_code == 422 and "95.123" not in bad.text
    both = client.post("/api/recommend", json={"항목코드": "12", "시군구코드": "260001", "lat": 37.5, "lon": 127.0})
    assert both.status_code == 422
    unknown_item = client.post("/api/recommend", json={"항목코드": "99", "시군구코드": "260001"})
    assert unknown_item.status_code == 422
