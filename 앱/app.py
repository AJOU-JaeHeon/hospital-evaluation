"""가까운 1등급 병원 - 시작 화면. 05_구현에서 `streamlit run 앱/app.py`로 실행한다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from 앱.공통 import footer, setup  # noqa: E402

setup("가까운 1등급 병원")
st.write("질환별로 가까운 1등급 병원을 찾는 웹앱입니다. 왼쪽 메뉴에서 화면을 고르세요.")
st.markdown(
    "- 질환별 1등급 찾기: 질환과 지역을 고르면 가까운 1등급 병원을 보여 줍니다.\n"
    "- 서울 대신 여기: 빅5급 병원 중 가까운 곳을 보여 줍니다.\n"
    "- 병원 상세: 병원의 공식 등급, 진료과목, 장비, 품질 점수를 보여 줍니다.\n"
    "- 지역 통계: 질환별 서울 진료 비율, 인구 대비 1등급 병원 수, 사각지대 지도를 보여 줍니다.\n"
    "- 관심 병원: 병원을 등록하고 지웁니다.")
st.write("거리는 모두 직선거리입니다.")
footer()
