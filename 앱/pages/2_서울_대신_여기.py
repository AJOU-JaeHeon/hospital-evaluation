"""화면 2. 서울 대신 여기 (처리 P04·P05, 명세서 문장 27)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

from 앱.공통 import (SCORE_LABEL, fmt, footer, open_detail, pick_sggu, setup)  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.질의 import (list_sggu, list_sido, near_big5_level, pareto_front,  # noqa: E402
                    scatter_points)

setup("서울 대신 여기")
st.write("공식 평가 등급 패턴이 빅5와 같은 수준인 병원")
conn = get_conn()
sggu_code, _ = pick_sggu(conn, list_sido, list_sggu)
if sggu_code is None:
    footer()
    st.stop()

rows = near_big5_level(conn, sggu_code)
if not rows:
    st.info("빅5급 병원 자료가 없습니다")
else:
    st.write("가까운 순으로 보여 줍니다. 이름을 누르면 병원 상세로 갑니다.")
    head = st.columns([3, 1.5, 1.8, 1.8, 1.8])
    for c, t in zip(head, ["병원", "직선거리", "가장 가까운 빅5까지", "절약 거리", "품질 점수"]):
        c.markdown(f"**{t}**")
    for r in rows:
        c = st.columns([3, 1.5, 1.8, 1.8, 1.8])
        with c[0]:
            open_detail(r["병원키"], r["병원명"], f"병원_{r['병원키']}")
        c[1].write(fmt(r["거리_km"], 1, "km"))
        c[2].write(fmt(r["빅5까지_km"], 1, "km"))
        c[3].write(fmt(r["절약_km"], 1, "km"))
        c[4].write(fmt(r["축소점수"]))
    st.caption(f"거리는 직선거리입니다. 절약 거리는 가장 가까운 빅5까지 거리에서 이 병원까지 거리를 뺀 값이고, 음수면 0입니다. {SCORE_LABEL}.")

st.subheader("거리와 품질 점수")
pts = scatter_points(conn, sggu_code)
if not pts:
    st.info("300km 안에 품질 점수가 있는 병원이 없습니다")
else:
    flags = pareto_front([(p["거리_km"], p["축소점수"]) for p in pts])
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter([p["거리_km"] for p, f in zip(pts, flags) if not f],
               [p["축소점수"] for p, f in zip(pts, flags) if not f],
               s=14, color="#9aa5b1", label="병원")
    front = sorted((p for p, f in zip(pts, flags) if f), key=lambda p: p["거리_km"])
    ax.step([p["거리_km"] for p in front], [p["축소점수"] for p in front], where="post",
            color="#c0392b", linewidth=1.5)
    ax.scatter([p["거리_km"] for p in front], [p["축소점수"] for p in front],
               s=36, color="#c0392b", label="더 가깝고 더 좋은 곳이 없는 병원")
    for p in front:
        ax.annotate(p["병원명"], (p["거리_km"], p["축소점수"]), fontsize=8,
                    xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("직선거리 (km)")
    ax.set_ylabel(SCORE_LABEL)
    ax.legend(loc="lower right")
    st.pyplot(fig)
    plt.close(fig)
    st.caption(f"점 {len(pts)}개(품질 점수가 있는 병원, 300km 이내). 경계선 위 병원은 {len(front)}곳입니다.")
footer()
