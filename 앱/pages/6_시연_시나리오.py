"""시연 시나리오 (처리 P27, 명세서 문장 42). 시나리오 8개를 보이고, 버튼을 누르면 값을 정해 해당 화면으로 보낸다.
시도·시군구·항목·사용자·병원은 코드를 적지 않고 이름이나 질의 결과로 찾는다. DB는 읽기만 한다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from 앱.공통 import DETAIL_PAGE, find_sggu_by_name, footer, md_safe, setup  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.자연어 import EXAMPLES  # noqa: E402
from 앱.질의 import (find_top_hospitals, hidden_hospitals, list_items,  # noqa: E402
                    list_sggu, list_sido, list_users)

PAGE_1 = "pages/1_질환별_1등급_찾기.py"
PAGE_2 = "pages/2_서울_대신_여기.py"
PAGE_4 = "pages/4_지역_통계.py"
PAGE_5 = "pages/5_관심_병원.py"
PAGE_7 = "pages/7_자연어_질문.py"
PAGE_8 = "pages/8_부모님_모실_곳.py"

setup("시연 시나리오")
st.write("발표 순서대로 누르면 해당 화면이 고른 값으로 열립니다. 이 화면은 DB를 읽기만 합니다.")
conn = get_conn()


def find_item(name):
    return next((r["항목코드"] for r in list_items(conn) if name in r["항목명"]), None)


def find_user(name):
    return next((u["사용자번호"] for u in list_users(conn) if u["이름"] == name), None)


def go(page, state, missing):
    """missing이 비어 있지 않으면 이동하지 않고 안내한다. 아니면 값을 넣고 화면을 옮긴다."""
    if missing:
        st.info(f"{missing}을(를) 찾을 수 없어 이동하지 않았습니다")
        return
    for k, v in state.items():
        if v is None:  # None을 넣으면 selectbox가 빈칸으로 보인다. 키를 지워 기본값(전체)으로 돌린다
            st.session_state.pop(k, None)
        else:
            st.session_state[k] = v
    st.switch_page(page)


# 시나리오마다 시연에 쓸 값을 이름으로 찾는다. 없으면 None으로 두고 버튼을 막는다.
colon = find_item("대장암")
s1_sido, s1_sggu = find_sggu_by_name(conn, "전남 목포시", list_sido, list_sggu)
if s1_sggu is None:
    s1_sido, s1_sggu = find_sggu_by_name(conn, "목포시", list_sido, list_sggu)
s2_sido, s2_sggu = find_sggu_by_name(conn, "울산 동구", list_sido, list_sggu)
# 시나리오 8: 2025년 평가 A·B가 섞인 요양원과 1등급을 포함한 요양병원이 함께 있는 시군구(실데이터에서 골랐다, 결과/시연_스크립트.md)
s8_sido, s8_sggu = find_sggu_by_name(conn, "대전 동구", list_sido, list_sggu)
hidden = hidden_hospitals(conn, 1)
s3 = hidden[0] if hidden else None
user2 = find_user("시연사용자2")
# 시나리오 5에서 등록할 병원: 시나리오 1 결과의 첫 병원
fav = None
if colon and s1_sggu:
    top = find_top_hospitals(conn, colon, s1_sggu["시군구코드"], None, 1)
    fav = top[0] if top else None

scenarios = [
    ("1. 질환별 1등급 병원 찾기", "화면 1 · 대장암, 목포시",
     "가까운 순 1등급 병원 목록과 필요 과목·장비 충족 수", PAGE_1,
     {"항목": colon, "시도": s1_sido and s1_sido["시도코드"], "시군구": s1_sggu and s1_sggu["시군구코드"], "반경": None},
     None if (colon and s1_sggu) else "대장암 또는 목포시"),
    ("2. 서울 대신 여기", "화면 2 · 울산 동구",
     "빅5급 병원과 빅5까지의 절약 거리", PAGE_2,
     {"시도": s2_sido and s2_sido["시도코드"], "시군구": s2_sggu and s2_sggu["시군구코드"]},
     None if s2_sggu else "울산 동구"),
    ("3. 숨은 우수 병원", f"화면 3 · {s3['병원명'] if s3 else '숨은 우수 병원 하나'}",
     "축소점수, 규모예측점수, 잔차와 `숨은 우수 병원: 예`", DETAIL_PAGE,
     {"선택병원키": s3["병원키"] if s3 else None},
     None if s3 else "숨은 우수 병원"),
    ("4. 지역 통계·사각지대", "화면 4 · 대장암",
     "서울 진료 비율과 사각지대(대장암이 빠르다. 항목 16·17·24는 1초를 넘어 피한다)", PAGE_4,
     {"항목": colon}, None if colon else "대장암 항목"),
    ("5. 관심 병원", "화면 5 · 시연사용자2",
     "등록, 같은 병원 다시 등록하면 `이미 등록한 병원입니다`, 삭제", PAGE_5,
     {"사용자": user2, "선택병원키": fav["병원키"] if fav else None},
     None if (user2 is not None and fav) else "시연사용자2 또는 등록할 병원"),
    ("6. 자연어로 묻기", "화면 7 · 예시 질문 하나",
     f"질문 칸에 `{EXAMPLES[0]}`가 채워진다. `질문하기`를 누르면 LLM이 쓴 SQL, 검사 결과, EXPLAIN, 결과가 나온다(키가 있어야 한다)", PAGE_7,
     {"질문": EXAMPLES[0]}, None),
    ("7. 근거 있는 병원 설명", f"화면 3 · {s3['병원명'] if s3 else '숨은 우수 병원 하나'}",
     "`이 병원 설명 만들기`를 누르면 근거 값만으로 쓴 설명과 숫자 대조 결과가 나온다(키가 있어야 한다)", DETAIL_PAGE,
     {"선택병원키": s3["병원키"] if s3 else None},
     None if s3 else "숨은 우수 병원"),
    ("8. 부모님 모실 곳 찾기", "화면 8 · 대전 동구",
     "같은 시군구의 요양원(건보공단 A~E, 평가연도 함께)과 요양병원(심평원 1~5등급)이 따로 두 표로 나오고, 둘이 다른 평가라는 안내가 보인다", PAGE_8,
     {"시도": s8_sido and s8_sido["시도코드"], "시군구": s8_sggu and s8_sggu["시군구코드"], "보기": "둘 다"},
     None if s8_sggu else "대전 동구"),
]

for i, (title, where, expect, page, state, missing) in enumerate(scenarios, 1):
    with st.container(border=True):
        st.subheader(title)
        st.write(where)
        st.caption(md_safe(f"보여 줄 것: {expect}"))
        if missing:
            st.info(f"{missing}을(를) 찾을 수 없습니다")
        if st.button("이 시나리오로 이동", key=f"시나리오_{i}", disabled=bool(missing)):
            go(page, state, missing)
footer()
