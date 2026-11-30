"""화면 8. 부모님 모실 곳 찾기 (처리 P30·P32, 명세서 문장 52~60). 시군구 안의 요양원(건보공단 A~E)과 요양병원(심평원 1~5)을 한 화면에 따로 보인다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from 앱.공통 import ELDERLY_BASIS_NOTE, md_safe, pick_sggu, setup  # noqa: E402
from 앱.설명 import explain_ltc  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.질의 import (add_ltc_favorite, list_sggu, list_sido, list_users, ltc_hospitals_in_sggu,  # noqa: E402
                    ltc_in_sggu, ltc_supply, ltc_supply_median)

DASH = "—"  # 값이 없을 때(0으로 나누지 못하거나 원본에 없음)
GRADE_DIFF_NOTE = "요양원 등급(A~E, 건보공단)과 요양병원 등급(1~5, 심평원)은 서로 다른 평가입니다."
VACANCY_NOTE = "빈자리는 기관에 문의하세요. 등급은 표시한 해의 평가입니다."
NO_RECORD = "이 기관의 평가 기록을 찾지 못했습니다(기관 재지정 등으로 기관 기호가 바뀌면 이전 평가가 이어지지 않습니다)"
CYCLE_NOTE = "평가 지표는 주기마다 다릅니다"
OLD_CYCLE = "이전 주기 평가"
SISI_NOTE = "정기평가와 기준이 다릅니다"
NO_LTC = "이 시군구에는 요양원이 없습니다"
UNKNOWN_MATCH = "이 시도에는 시군구를 확인하지 못한 기관이 있어, 이 시군구에 요양원이 있는지 알 수 없습니다."
UNKNOWN_CODE = "이 시군구는 기관을 연결할 행정기관코드가 없어 요양원을 찾지 못했습니다. 요양원이 없다는 뜻이 아닙니다."
DEMENTIA_NOTE = "입소 정원에 치매전담실 정원은 넣지 않았습니다."
SOURCE_NOTE = "요양원 등급은 건보공단 장기요양기관 평가, 요양병원 등급은 심평원 요양병원 적정성평가 결과입니다."
# 차이 설명: 사용자가 2026-12-01에 승인한 후보 1·3·4번(Task 28 Step 3). 문장과 출처를 바꾸지 않는다.
DIFF_SENTENCES = [
    ("노인요양시설은 치매·중풍 등 노인성질환 등으로 심신에 상당한 장애가 발생하여 도움을 필요로 하는 노인을 입소시키는 시설이다.",
     "노인복지법 제34조제1항(노인의료복지시설)"),
    ("요양병원은 의료법상 병원급 의료기관의 하나로, 의사·치과의사 또는 한의사가 주로 입원환자를 대상으로 의료행위를 하는 곳이다.",
     "의료법 제3조제2항제3호 라목"),
    ("노인장기요양보험의 시설급여는 장기요양기관에 장기간 입소한 수급자에게 신체활동 지원 및 심신기능의 유지·향상을 위한 교육·훈련 등을 제공하는 급여이다.",
     "노인장기요양보험법 제23조제1항제2호"),
]


def ratio(v):
    return DASH if v is None else f"{v:.1f}"


def remark(r):
    """등급 옆에 붙는 표시. 평가가 없으면 안내 문장, 오래된 주기와 수시평가는 따로 알린다."""
    if r["등급"] is None:
        return NO_RECORD
    parts = []
    if r["이전주기"]:
        parts.append(OLD_CYCLE)
    if r["수시연도"] is not None:
        parts.append(f"수시평가 {r['수시연도']} {r['수시등급']} ({SISI_NOTE})")
    return " / ".join(parts)


def show_explain(homes):
    """고른 요양원의 설명. 성공한 기관만 다시 부르지 않는다(실패는 버튼을 누르면 다시 시도한다)."""
    with st.container(border=True):
        st.markdown("**요양원 설명 만들기**")
        names = {r["기관코드"]: r["기관명"] for r in homes}
        if st.session_state.get("설명_기관") not in names:
            st.session_state.pop("설명_기관", None)  # 시군구가 바뀌면 이전 기관은 선택지에 없다
        code = st.selectbox("요양원", list(names), key="설명_기관", format_func=names.get)
        if st.button("이 요양원 설명 만들기", key="요양설명버튼"):
            cache = st.session_state.setdefault("요양원설명", {})
            if not cache.get(code, {}).get("ok"):
                with st.spinner("설명을 만드는 중입니다"):
                    cache[code] = explain_ltc(conn, code)
        r = st.session_state.get("요양원설명", {}).get(code)
        if r is None:
            return
        if r["ok"]:
            for t in r["문장"]:
                st.write(md_safe(t))
            st.caption(md_safe(GRADE_DIFF_NOTE))
        elif r["걸린숫자"]:
            st.warning("설명을 만들지 못했습니다(근거에 없는 숫자)")
            st.write("걸린 숫자: " + ", ".join(r["걸린숫자"]))
        else:
            st.warning(md_safe(r["이유"]))
        if r["근거"]:
            with st.expander("이 설명의 숫자는 모두 아래 값에서 나왔습니다"):
                rows = [{"항목": k, "값": str(v)} for k, v in r["근거"].items() if k != "시군구"]
                rows += [{"항목": f"시군구: {k}", "값": str(v)} for k, v in r["근거"].get("시군구", {}).items()]
                st.dataframe(rows, hide_index=True, width="stretch")


setup("부모님 모실 곳 찾기")
conn = get_conn()

sggu_code, sggu_row = pick_sggu(conn, list_sido, list_sggu)
view = st.radio("보기", ["둘 다", "요양원", "요양병원"], key="보기", horizontal=True)
if sggu_code is None:
    st.caption(SOURCE_NOTE)
    st.stop()

with st.expander("요양원과 요양병원은 어떻게 다른가"):
    for sentence, source in DIFF_SENTENCES:
        st.write(md_safe(sentence))
        st.caption(md_safe(f"출처: {source}"))

sup = ltc_supply(conn, sggu_code)
unknown = None   # 입소시설이 0인 이유가 시군구를 연결하지 못한 것이면 '없다'고 말하지 않는다
if sup is not None and sup["입소시설수"] == 0:
    unknown = UNKNOWN_MATCH if sup["대응누락"] else UNKNOWN_CODE if sup["행정코드없음"] else None

if view in ("둘 다", "요양원"):
    homes = ltc_in_sggu(conn, sggu_code)
    st.subheader(f"요양원 (건보공단 장기요양기관 평가, A~E) {len(homes):,}곳")
    if not homes:
        st.info(unknown or NO_LTC)
    else:
        st.dataframe(
            [{"등급": r["등급"] or "평가 없음", "평가연도": str(r["평가연도"]) if r["평가연도"] is not None else DASH,
              "비고": remark(r), "기관명": r["기관명"], "유형": r["유형명"] or DASH,
              "정원": int(r["입소정원"]), "요양보호사 1명당 정원": ratio(r["요양보호사당정원"]),
              "간호인력 1명당 정원": ratio(r["간호인력당정원"]), "등급 이력": r["이력"] or DASH,
              "연속 A": f"{r['연속A']}회" if r["연속A"] is not None else DASH, "직전 대비": r["변화"] or DASH}
             for r in homes], hide_index=True, width="stretch")
        st.caption(VACANCY_NOTE)
        st.caption(CYCLE_NOTE + ". 등급 이력은 그 해 기준으로 받은 등급의 나열이고, 총점은 주기 사이에서 비교하지 않습니다.")
        st.caption(DEMENTIA_NOTE + " 인력 비율은 입소 정원을 인원으로 나눈 값이고, 없으면 " + DASH + "로 보입니다.")

        show_explain(homes)

        users = list_users(conn)
        with st.container(border=True):
            st.markdown("**관심 요양원에 담기**")
            if not users:
                st.info("시연 사용자가 없습니다")
            else:
                label = {u["사용자번호"]: f"{u['이름']} ({u['시도명']} {u['시군구명']})" for u in users}
                names = {r["기관코드"]: r["기관명"] for r in homes}
                if st.session_state.get("요양_기관") not in names:
                    st.session_state.pop("요양_기관", None)  # 시군구가 바뀌면 이전 기관은 선택지에 없다
                c = st.columns([2, 3, 3, 1.5])
                uno = c[0].selectbox("사용자", list(label), key="요양_사용자", format_func=label.get)
                code = c[1].selectbox("요양원", list(names), key="요양_기관", format_func=names.get)
                memo = c[2].text_input("메모(선택)", key="요양_메모", max_chars=200)
                c[3].write("")
                if c[3].button("관심 요양원에 담기", key="요양_담기"):
                    if add_ltc_favorite(conn, uno, code, memo or None):
                        st.success(f"{names[code]}을(를) 등록했습니다. 화면 5에서 볼 수 있습니다")
                    else:
                        st.warning("이미 등록한 요양원입니다")

if view == "둘 다":
    st.caption(md_safe(GRADE_DIFF_NOTE))

if view in ("둘 다", "요양병원"):
    hosp = ltc_hospitals_in_sggu(conn, sggu_code)
    st.subheader(f"요양병원 (심평원 요양병원 적정성평가, 1~5등급) {len(hosp):,}곳")
    if view == "요양병원":
        st.caption(md_safe(GRADE_DIFF_NOTE))
    if not hosp:
        st.info("이 시군구에는 등급을 받은 요양병원이 없습니다")
    else:
        st.dataframe([{"등급": f"{r['등급']}등급", "기관명": r["병원명"],
                       "의사 수": r["의사수"] if r["의사수"] is not None else DASH,
                       "병상 수": r["병상수"] if r["병상수"] is not None else DASH} for r in hosp],
                     hide_index=True, width="stretch")

# 이 시군구의 자리
st.subheader("이 시군구의 자리")
if unknown:
    st.info(unknown)
elif sup is None or sup["입소시설수"] == 0:
    st.info("요양원 없음: 이 시군구에는 입소시설(요양원)이 없어 공급 지표를 내지 않습니다")
else:
    med, n_med = ltc_supply_median(conn)
    cols = st.columns(5)
    H_PER1000 = "고령 인구 1천 명당 입소 정원"
    if sup["고령천명당정원"] is None:
        cols[0].metric("고령천명당 정원", DASH, "고령 인구 자료가 없습니다", delta_color="off", help=H_PER1000)
    else:
        cols[0].metric("고령천명당 정원", f"{sup['고령천명당정원']:.1f}",
                       f"전국 시군구 중앙값 {med:.1f}" if med is not None else None, delta_color="off", help=H_PER1000)
    cols[1].metric("입소시설", f"{sup['입소시설수']:,}곳", help="입소시설 수")
    cols[2].metric("입소 정원", f"{int(sup['입소정원']):,}명")
    cols[3].metric("A등급 정원", DASH if sup["A정원비율"] is None else f"{sup['A정원비율'] * 100:.1f}%",
                   help="A등급 정원 비율(2025년 평가)")
    cols[4].metric("평가없음 정원",
                   DASH if sup["평가없음정원비율"] is None else f"{sup['평가없음정원비율'] * 100:.1f}%",
                   help="평가 기록이 없는 기관의 정원 비율")
    st.caption(ELDERLY_BASIS_NOTE)
    if med is not None:
        st.caption(f"중앙값은 요양원이 있고 시군구를 모두 확인한 시도의 시군구 {n_med:,}곳으로 셉니다.")
    st.caption("A등급 정원 비율은 2025년 평가를 받은 기관의 정원만 분모로 씁니다.")
    if sup["대응누락"]:
        st.caption("이 시도에는 시군구를 확인하지 못한 기관이 있어, 이 시군구 값에 들어가지 않은 정원이 있을 수 있습니다.")
st.caption(SOURCE_NOTE)
