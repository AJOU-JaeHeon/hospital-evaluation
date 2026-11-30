"""가까운 1등급 병원 - 홈 대시보드 (처리 P27, 명세서 문장 41). 05_구현에서 `streamlit run 앱/app.py`로 실행한다.
모든 값은 질의 함수가 돌려준 DB 값이다. 읽기 전용이고 느린 4_사각지대는 부르지 않는다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

from 앱.공통 import SCORE_LABEL, SOURCE_NOTICE, fmt, footer, open_detail, setup  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.질의 import (dashboard_summary, hidden_hospitals, list_items,  # noqa: E402
                    model_pipeline_summary, read_size_r2, score_histogram, sido_first_grade_counts, type_distribution)

setup("가까운 1등급 병원")
st.write("질환별로 가까운 1등급 병원을 찾는 웹앱입니다. 왼쪽 메뉴에서 화면을 고르거나 `시연 시나리오`에서 순서대로 눌러 보세요. 거리는 모두 직선거리입니다.")
conn = get_conn()
summary = dashboard_summary(conn)

# ① 요약 카드
cards = st.columns(6)
for col, label, key in zip(cards, ["병원", "종합병원급", "품질 점수 산출 병원", "숨은 우수 병원", "평가 항목", "요양원(입소시설)"],
                           ["병원수", "종합병원급_병원수", "품질점수_병원수", "숨은우수_병원수", "평가항목수", "요양원수"]):
    col.metric(label, f"{summary[key]:,}")

# ①-2 원본에 없는 정보: 모델이 만든 값의 흐름
st.subheader("원본에 없는 정보")
pipe = model_pipeline_summary(conn)
r2 = read_size_r2()
flow = st.columns(4)
flow[0].metric("원본 등급표", f"{pipe['등급칸수']:,}칸", f"종합병원급 {pipe['등급병원수']:,}곳 x 모델 항목 {pipe['모델항목수']:,}개 = {pipe['등급병원수'] * pipe['모델항목수']:,}칸 중 등급 행이 있는 칸만 센다", delta_color="off")
flow[1].metric("행렬분해(품질 점수)", f"{pipe['품질점수_병원수']:,}곳", "병원별 축소점수", delta_color="off")
flow[2].metric("규모 회귀 R²(랜덤 포레스트)", fmt(r2, 3), "결과/규모분석.md의 5겹 교차검증", delta_color="off")
flow[3].metric("숨은 우수 병원", f"{pipe['숨은우수_병원수']:,}곳", "규모 대비 점수가 높은 병원(잔차 기준)", delta_color="off")
st.caption("원본 등급표 → 행렬분해 → 규모 회귀 → 숨은 우수 병원. 원본에는 품질 점수와 숨은 우수 여부가 없고 이 프로젝트가 계산했습니다.")

# ② 시도별 1등급 병원 수
st.subheader("시도별 1등급 병원 수")
items = list_items(conn)
if not items:
    st.info("고를 수 있는 평가항목이 없습니다")
else:
    item = st.selectbox("평가항목(질환)", [r["항목코드"] for r in items], key="항목",
                        format_func={r["항목코드"]: r["항목명"] for r in items}.get)
    counts = sido_first_grade_counts(conn, item)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.bar([r["시도명"] for r in counts], [r["일등급병원수"] for r in counts], color="#2874a6")
    ax.set_ylabel("1등급 병원 수")
    st.pyplot(fig)
    plt.close(fig)
    st.caption("천식은 양호 병원을 1등급 병원으로 센다." if item == "16" else "등급 1인 병원을 센다.")

# ③ 종별 분포
st.subheader("병원 종별 분포")
types = type_distribution(conn)
if not types:
    st.info("병원 자료가 없습니다")
else:
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.barh([r["종별명"] for r in types][::-1], [r["병원수"] for r in types][::-1], color="#5d6d7e")
    ax.set_xlabel("병원 수")
    st.pyplot(fig)
    plt.close(fig)

# ④ 품질 점수 분포와 빅5 위치
st.subheader("품질 점수 분포")
hist = score_histogram(conn)
if not hist["병원수"]:
    st.info("품질 점수가 있는 병원이 없습니다")
else:
    edges = hist["구간경계"]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.bar(edges[:-1], hist["병원수"], width=[b - a for a, b in zip(edges, edges[1:])],
           align="edge", color="#aab7b8", edgecolor="white")
    for i, p in enumerate(hist["빅5점수"]):
        ax.axvline(p["축소점수"], color="#c0392b", linewidth=1.2, label="빅5" if i == 0 else None)
    ax.set_xlabel(SCORE_LABEL)
    ax.set_ylabel("병원 수")
    if hist["빅5점수"]:
        ax.legend()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("저장된 축소점수 그대로 구간을 나눈 막대이고, 빨간 선은 비교기준병원 빅5의 점수입니다. "
               + "빅5: " + ", ".join(f"{p['병원명']} {fmt(p['축소점수'])}" for p in hist["빅5점수"]))

# ⑤ 숨은 우수 병원
st.subheader("숨은 우수 병원 상위")
hidden = hidden_hospitals(conn)
if not hidden:
    st.info("숨은 우수 병원이 없습니다")
else:
    head = st.columns([3, 1.5, 1.4, 1.6, 1.4])
    for c, t in zip(head, ["병원(누르면 병원 상세)", "시군구", "축소점수", "규모예측점수", "잔차"]):
        c.markdown(f"**{t}**")
    for r in hidden:
        c = st.columns([3, 1.5, 1.4, 1.6, 1.4])
        with c[0]:
            open_detail(r["병원키"], r["병원명"], f"숨은우수_{r['병원키']}")
        c[1].write(r["시군구명"])
        c[2].write(fmt(r["축소점수"]))
        c[3].write(fmt(r["규모예측점수"]))
        c[4].write(fmt(r["잔차"]))
    st.caption("잔차 = 축소점수 - 규모예측점수. 규모에 비해 공식 평가 등급 패턴이 좋은 병원입니다. 잔차가 큰 순서입니다.")

# ⑥ 데이터 현황
st.subheader("데이터 현황")
with st.container(border=True):
    st.write(f"품질 점수 모델버전: {summary['모델버전']}")
    if summary["인구_적재월"] is None:
        st.info("인구 자료가 아직 적재되지 않았습니다")
    else:
        ym = summary["인구_적재월"]
        st.write(f"인구 통계연월: {ym[:4]}년 {ym[4:]}월")
    st.write(f"장기요양 시설 현황 기준일: 2026-06-10 (건보공단), 평가 최신 판: {summary['요양평가_최신판'] or '없음'}")
    rng = summary["질병통계_연도범위"]
    if rng is None:
        st.write("질병통계: 적재되지 않았습니다")
    else:
        st.write(f"질병통계 연도: {rng[0]}~{rng[1]}")
        st.caption(SOURCE_NOTICE)
footer()
