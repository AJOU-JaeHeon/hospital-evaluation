"""화면 5. 관심 병원 (처리 P11·P12·P13, 명세서 문장 32). 등록·삭제는 질의 함수 안에서 트랜잭션이다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from 앱.공통 import footer, open_detail, setup  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.질의 import (add_favorite, hospital_detail, list_favorites, list_ltc_favorites, list_users,
                    remove_favorite, remove_ltc_favorite, update_favorite_memo)  # noqa: E402

setup("관심 병원")
conn = get_conn()

users = list_users(conn)
if not users:
    st.info("시연 사용자가 없습니다")
    footer()
    st.stop()
label = {u["사용자번호"]: f"{u['이름']} ({u['시도명']} {u['시군구명']})" for u in users}
uno = st.selectbox("사용자", list(label), key="사용자", format_func=label.get)

# 등록: 화면 1·2·3에서 고른 병원을 등록한다
st.subheader("병원 등록")
sel = st.session_state.get("선택병원키")
base = hospital_detail(conn, sel)["기본"] if sel else None
if base is None:
    st.info("병원 상세 화면에서 병원을 먼저 선택하세요")
else:
    st.selectbox("병원", [sel], key="병원키", format_func=lambda k: base["병원명"])
    memo = st.text_input("메모(선택)", key="메모", max_chars=200)
    if st.button("관심 병원에 등록", key="등록"):
        if add_favorite(conn, uno, sel, memo or None):
            st.success(f"{base['병원명']}을(를) 등록했습니다")
        else:
            st.warning("이미 등록한 병원입니다")

# 삭제
st.subheader("등록한 병원")
favs = list_favorites(conn, uno)
if not favs:
    st.info("등록한 병원이 없습니다")
for f in favs:
    c = st.columns([3, 1.4, 3, 1])
    with c[0]:
        open_detail(f["병원키"], f["병원명"], f"병원_{f['병원키']}")
    c[1].write(str(f["등록일"]))
    with c[2]:
        st.text(f["메모"] or "메모 없음")
        with st.expander("메모 수정"):
            with st.form(f"메모수정_{uno}_{f['병원키']}"):
                updated = st.text_input("메모", value=f["메모"] or "", max_chars=200)
                if st.form_submit_button("메모 저장"):
                    update_favorite_memo(conn, uno, f["병원키"], updated.strip() or None)
                    st.rerun()
    if c[3].button("삭제", key=f"삭제_{f['병원키']}"):
        remove_favorite(conn, uno, f["병원키"])
        st.rerun()

# 관심 요양원(화면 8에서 담는다)
st.subheader("등록한 요양원")
ltc_favs = list_ltc_favorites(conn, uno)
if not ltc_favs:
    st.info("등록한 요양원이 없습니다. 화면 8에서 담을 수 있습니다")
for f in ltc_favs:
    c = st.columns([3, 1.4, 3, 1])
    c[0].write(f["기관명"])
    c[1].write(str(f["등록일"]))
    c[2].write(f["메모"] or "메모 없음")
    if c[3].button("삭제", key=f"요양삭제_{f['기관코드']}"):
        remove_ltc_favorite(conn, uno, f["기관코드"])
        st.rerun()
footer()
