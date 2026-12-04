"""화면 3. 병원 상세 (처리 P06·P07, 명세서 문장 28·29). 화면 3에서 바로 관심병원으로 등록할 수 있다(P12)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from 앱.문구 import GEMINI_EXPLAIN_NOTICE, MODEL_VALUE_NOTE, MODEL_VALUE_TITLE  # noqa: E402
from 앱.공통 import (NO_SCORE, SCORE_LABEL, fmt, footer, grade_text, md_safe, setup,  # noqa: E402
                    stop_with_footer)
from 앱.설명 import explain_hospital  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.질의 import add_favorite, hospital_detail, list_users  # noqa: E402

setup("병원 상세")
conn = get_conn()

key = st.session_state.get("선택병원키")
if not key:
    st.info("목록에서 병원을 먼저 선택하세요")
    stop_with_footer()

d = hospital_detail(conn, key)
base = d["기본"]
if base is None:
    st.warning("선택한 병원을 찾을 수 없습니다")
    stop_with_footer()

st.header(base["병원명"])
st.write(f"{base['종별명']} · {base['시도명']} {base['시군구명']}")
st.write(f"주소: {base['주소']}")
st.write(f"전화번호: {base['전화번호'] or '없음'}")
st.caption(f"총의사수 {fmt(base['총의사수'], 0)} · 의과전문의수 {fmt(base['의과전문의수'], 0)} · 총병상수 {fmt(base['총병상수'], 0)}")

q = d["품질"]


def show_grades():
    st.subheader("공식 평가 등급")
    if not d["평가"]:
        st.info("평가 대상 아님")
    else:
        st.dataframe([{"평가항목": r["항목명"], "등급": grade_text(r)} for r in d["평가"]],
                     hide_index=True, width="stretch")


def show_score():
    c = st.columns(4)
    c[0].metric("축소점수", fmt(q["축소점수"]))
    c[1].metric("원점수", fmt(q["원점수"]))
    c[2].metric("평가항목수(신뢰도)", fmt(q["평가항목수"], 0))
    c[3].metric("숨은 우수 병원", "예" if q["숨은우수여부"] else "아니오")
    c = st.columns(2)
    c[0].metric("규모예측점수", fmt(q["규모예측점수"]))
    c[1].metric("잔차(축소점수 - 규모예측)", fmt(q["잔차"]))
    st.caption("축소점수는 평가항목 수가 적은 병원의 점수를 평균 쪽으로 당긴 값입니다. 단위가 없는 참고 지표입니다.")
    if d["기여항목"]:
        st.write("점수를 움직인 항목((등급 - 항목평균) x 요인가중치, 양수는 점수를 올린 항목)")
        st.dataframe([{"평가항목": r["항목명"], "등급": int(r["등급"]), "항목평균": round(r["항목평균"], 2),
                       "기여": round(r["기여"], 3)} for r in d["기여항목"]],
                     hide_index=True, width="stretch")


def show_explain():
    st.caption(GEMINI_EXPLAIN_NOTICE)
    if st.button("이 병원 설명 만들기", key="설명버튼"):
        cache = st.session_state.setdefault("병원설명", {})
        if not cache.get(key, {}).get("ok"):  # 성공한 병원만 다시 부르지 않는다. 실패는 버튼을 누르면 다시 시도한다
            with st.spinner("설명을 만드는 중입니다"):
                cache[key] = explain_hospital(conn, key)
    r = st.session_state.get("병원설명", {}).get(key)
    if r is None:
        return
    if r["ok"]:
        for s in r["문장"]:
            st.write(md_safe(s))
    elif r["걸린숫자"]:
        st.warning("설명을 만들지 못했습니다(근거에 없는 숫자)")
        st.write(md_safe("걸린 숫자: " + ", ".join(r["걸린숫자"])))
    else:
        st.warning(md_safe(r["이유"]))
    if r["근거"]:
        with st.expander("이 설명의 숫자는 모두 아래 값에서 나왔습니다"):
            ev = r["근거"]
            rows = [{"항목": k, "값": str(v)} for k, v in ev.items()
                    if k not in ("등급", "올린항목", "내린항목")]
            rows += [{"항목": f"등급: {k}", "값": str(v)} for k, v in ev["등급"].items()]
            rows += [{"항목": f"올린항목: {c['항목명']}", "값": str(c["기여"])} for c in ev["올린항목"]]
            rows += [{"항목": f"내린항목: {c['항목명']}", "값": str(c["기여"])} for c in ev["내린항목"]]
            st.dataframe(rows, hide_index=True, width="stretch")


if q is None:
    show_grades()
    st.subheader(SCORE_LABEL)
    st.info(NO_SCORE)  # 명세서 29: 품질 점수가 없는 병원은 이 문구를 쓴다
else:
    left, right = st.columns(2)
    with left:
        show_grades()
    with right:
        st.subheader(MODEL_VALUE_TITLE)
        st.caption(MODEL_VALUE_NOTE)
        st.markdown(f"**{SCORE_LABEL}**")
        show_score()
        show_explain()

st.subheader("진료과목별 전문의수")
if d["진료과목"]:
    st.dataframe([{"진료과목": r["과목명"], "전문의수": r["전문의수"]} for r in d["진료과목"]],
                 hide_index=True, width="stretch")
else:
    st.write("자료 없음")

st.subheader("장비")
if d["장비"]:
    st.dataframe([{"장비": r["장비명"], "대수": r["대수"]} for r in d["장비"]],
                 hide_index=True, width="stretch")
else:
    st.write("자료 없음")

st.subheader("간호등급")
if d["간호등급"]:
    st.dataframe([{"유형": r["유형명"], "등급": r["등급"]} for r in d["간호등급"]],
                 hide_index=True, width="stretch")
else:
    st.write("자료 없음")

st.subheader("관심 병원으로 등록")
users = list_users(conn)
if not users:
    st.info("등록할 수 있는 사용자가 없습니다")
else:
    uno = st.selectbox("사용자", [u["사용자번호"] for u in users], key="등록사용자",
                       format_func={u["사용자번호"]: u["이름"] for u in users}.get)
    memo = st.text_input("메모(선택)", key="등록메모", max_chars=200)
    if st.button("관심 병원에 등록", key="등록"):
        if add_favorite(conn, uno, key, memo or None):
            st.success("관심 병원에 등록했습니다")
        else:
            st.warning("이미 등록한 병원입니다")
footer()
