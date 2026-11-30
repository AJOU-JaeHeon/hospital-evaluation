"""화면들이 함께 쓰는 문구와 작은 도우미. SQL은 없다."""
import matplotlib
import streamlit as st

matplotlib.rcParams["font.family"] = "AppleGothic"
matplotlib.rcParams["axes.unicode_minus"] = False

DISCLAIMER = "등급은 심평원 적정성 평가(과정 지표 중심) 결과이며, 품질 점수는 이 등급들을 요약한 참고 지표입니다."
NO_SCORE = "품질 점수는 종합병원급(상급종합·종합병원)만 산출합니다"
SCORE_LABEL = "품질 점수(참고 지표, 단위 없음)"
SOURCE_NOTICE = "본 저작물은 '건강보험심사평가원'에서 2026년 작성하여 공공누리 제1유형으로 개방한 '질병 소분류(3단 상병) 통계'를 이용하였으며, 해당 저작물은 '건강보험심사평가원 보건의료빅데이터개방시스템(opendata.hira.or.kr)'에서 무료로 내려받을 수 있습니다."
NO_RESULT = "조건에 맞는 병원이 없습니다"
ELDERLY_BASIS_NOTE = "고령 인구는 2026년 10월 주민등록 기준입니다. 총인구는 2026년 9월 기준입니다."
DETAIL_PAGE = "pages/3_병원_상세.py"


def setup(title):
    st.set_page_config(page_title=title, layout="wide")
    st.title(title)


def footer():
    """모든 화면 맨 아래 안내 문구. st.stop() 앞에서도 부른다."""
    st.caption(DISCLAIMER)


def md_safe(text):
    """마크다운으로 그려지는 글에서 ~ 두 개가 취소선이 되지 않게 역슬래시를 붙인다. 상수 원문은 고치지 않고 화면에 보낼 때만 쓴다."""
    return text.replace("~", "\\~")


def stop_with_footer():
    footer()
    st.stop()


def fmt(v, nd=2, unit=""):
    """값이 없으면 '없음'. 지어낸 값을 넣지 않는다."""
    if v is None:
        return "없음"
    return f"{v:,.{nd}f}{unit}"


def grade_text(row):
    if row["결과구분"] == "등급" and row["등급"] is not None:
        return f"{int(row['등급'])}등급"
    return row["결과구분"]  # 등급제외, 양호


def open_detail(병원키, 병원명, key):
    """병원 이름 버튼. 누르면 화면 3으로 간다."""
    if st.button(병원명, key=key, type="tertiary"):
        st.session_state["선택병원키"] = 병원키
        st.switch_page(DETAIL_PAGE)


def pick_sggu(conn, list_sido, list_sggu):
    """시도 → 시군구 선택. 시군구 코드와 행을 돌려준다(없으면 None)."""
    sido = list_sido(conn)
    sido_code = st.selectbox("시도", [r["시도코드"] for r in sido], key="시도",
                             format_func={r["시도코드"]: r["시도명"] for r in sido}.get)
    sggu = list_sggu(conn, sido_code)
    codes = [r["시군구코드"] for r in sggu]
    if st.session_state.get("시군구") not in codes:
        st.session_state.pop("시군구", None)  # 시도를 바꾸면 이전 시군구는 선택지에 없다
    if not codes:
        st.info("이 시도에는 고를 수 있는 시군구가 없습니다")
        return None, None
    code = st.selectbox("시군구", codes, key="시군구",
                        format_func={r["시군구코드"]: r["시군구명"] for r in sggu}.get)
    return code, next(r for r in sggu if r["시군구코드"] == code)


def find_sggu_by_name(conn, name, list_sido, list_sggu):
    """'울산 동구', '목포시'처럼 이름으로 시군구를 찾는다. (시도 행, 시군구 행)을 돌려주고 없으면 (None, None).
    공백은 무시하고, 시군구명 자체 또는 시도명+시군구명이 이름과 같으면 맞는 것으로 본다."""
    want = name.replace(" ", "")
    for s in list_sido(conn):
        for g in list_sggu(conn, s["시도코드"]):
            if want in (g["시군구명"], s["시도명"] + g["시군구명"]):
                return s, g
    return None, None
