"""화면 1. 질환별 1등급 병원 찾기 (처리 P01·P02·P03, 명세서 문장 24~26, 29)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from 앱.공통 import (NO_RESULT, NO_SCORE, SCORE_LABEL, fmt, footer, open_detail, pick_sggu,  # noqa: E402
                    setup)
from 앱.연결 import get_conn  # noqa: E402
from 앱.문구 import HOSPITAL_GRADES_DATE, HOSPITAL_RECORDS_DATE  # noqa: E402
from 앱.질의 import find_top_hospitals, list_items, list_sggu, list_sido  # noqa: E402

setup("질환별 1등급 병원 찾기")
conn = get_conn()

items = list_items(conn)
if not items:
    st.info("고를 수 있는 평가항목이 없습니다")
    footer()
    st.stop()
item = st.selectbox("평가항목(질환)", [r["항목코드"] for r in items], key="항목",
                    format_func={r["항목코드"]: r["항목명"] for r in items}.get)
if item == "16":
    st.caption("천식은 양호 병원을 1등급 병원으로 보여 줍니다.")
sggu_code, _ = pick_sggu(conn, list_sido, list_sggu)
radius = st.selectbox("반경", [None, 1, 10, 50, 100], key="반경",
                      format_func=lambda v: "전체" if v is None else f"{v}km")

if sggu_code is None:
    footer()
    st.stop()

rows = find_top_hospitals(conn, item, sggu_code, radius)
if not rows:
    st.info(NO_RESULT)
    footer()
    st.stop()

order = st.radio("목록 정렬", ("가까운 순", "품질 점수 높은 순"), horizontal=True)
if order == "품질 점수 높은 순":
    rows.sort(key=lambda row: (row["축소점수"] is None, -(row["축소점수"] or 0), row["거리_km"]))
st.write(f"가까운 1등급 병원 {len(rows)}곳(최대 20곳). 이름을 누르면 병원 상세로 갑니다.")
head = st.columns([3, 1.4, 1.4, 1.6, 1.6, 1.6])
for c, t in zip(head, ["병원", "종별", "직선거리", "필요 전문의", "필요 장비", "품질 점수"]):
    c.markdown(f"**{t}**")
for r in rows:
    c = st.columns([3, 1.4, 1.4, 1.6, 1.6, 1.6])
    with c[0]:
        open_detail(r["병원키"], r["병원명"], f"병원_{r['병원키']}")
        st.caption(r["주소"])
    c[1].write(r["종별명"])
    c[2].write(fmt(r["거리_km"], 1, "km"))
    c[3].write("기준 없음" if r["필요과목_전체"] == 0 else f"{r['필요과목_충족']}/{r['필요과목_전체']}")
    c[4].write("기준 없음" if r["필요장비_전체"] == 0 else f"{r['필요장비_충족']}/{r['필요장비_전체']}")
    c[5].write(fmt(r["축소점수"]))
st.caption("거리는 직선거리입니다. 필요 전문의·장비는 그 질환에 필요한 과목·장비 중 갖춘 수와 전체 수입니다.")
st.caption(f"{SCORE_LABEL}. 점수 칸이 '없음'이면 {NO_SCORE}.")
st.caption(f"심평원 병원평가 {HOSPITAL_GRADES_DATE} · 인력·장비 자료 {HOSPITAL_RECORDS_DATE}")
footer()
