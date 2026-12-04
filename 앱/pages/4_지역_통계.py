"""화면 4. 지역 통계·사각지대 (처리 P08·P09·P10, 명세서 문장 30·31)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

from 앱.공통 import ELDERLY_BASIS_NOTE, SOURCE_NOTICE, fmt, footer, setup  # noqa: E402
from 앱.연결 import get_conn  # noqa: E402
from 앱.문구 import MAP_TILE_NOTICE  # noqa: E402
from 앱.지도 import region_map_url, render_region_map  # noqa: E402
from 앱.질의 import (list_items, ltc_ranking_exclusions, ltc_sido_supply, ltc_supply_ranking,
                    region_stats)  # noqa: E402

setup("지역 통계·사각지대")
conn = get_conn()

items = list_items(conn)
if not items:
    st.info("고를 수 있는 평가항목이 없습니다")
    footer()
    st.stop()
item = st.selectbox("평가항목(질환)", [r["항목코드"] for r in items], key="항목",
                    format_func={r["항목코드"]: r["항목명"] for r in items}.get)
stats = region_stats(conn, item)

# 1) 서울 진료 비율
st.subheader("전국 환자 중 서울 소재 병원 진료 비율")
seoul = [r for r in stats["서울비율"] if r["서울비율"] is not None]
if not seoul:
    st.info("이 평가항목에는 대응하는 질병통계가 없습니다")
else:
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for name in dict.fromkeys(r["상병명"] for r in seoul):
        part = [r for r in seoul if r["상병명"] == name]
        ax.plot([r["연도"] for r in part], [r["서울비율"] for r in part], marker="o", label=name)
    ax.set_xlabel("연도")
    ax.set_ylabel("서울 환자 비율 (%)")
    ax.set_xticks(sorted({r["연도"] for r in seoul}))
    ax.legend(fontsize=8)
    st.pyplot(fig)
    plt.close(fig)
    st.caption("서울 소재 병원 환자수 / 전국 환자수. 질병통계에 대응 상병이 있는 항목만 값이 있습니다.")
st.caption(SOURCE_NOTICE)

# 2) 인구 10만 명당 1등급 병원 수
st.subheader("시도별 인구 10만 명당 1등급 병원 수")
pop = stats["인구대비"]
if not pop or all(r["인구10만명당"] is None for r in pop):
    st.info("인구 자료가 아직 적재되지 않았습니다")
else:
    fig, ax = plt.subplots(figsize=(8, 4))
    shown = [r for r in pop if r["인구10만명당"] is not None]
    ax.bar([r["시도명"] for r in shown], [r["인구10만명당"] for r in shown], color="#2874a6")
    ax.set_ylabel("인구 10만 명당 1등급 병원 수")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    st.pyplot(fig)
    plt.close(fig)
    missing = [r["시도명"] for r in pop if r["인구10만명당"] is None]
    if missing:
        st.caption("인구 자료가 없는 시도: " + ", ".join(missing))
if pop:
    st.dataframe([{"시도": r["시도명"], "1등급 병원 수": r["일등급병원수"],
                   "총인구수": fmt(r["총인구수"], 0), "인구 10만 명당": fmt(r["인구10만명당"])} for r in pop],
                 hide_index=True, width="stretch")

# 3) 사각지대 지도
st.subheader("시군구에서 가장 가까운 병원까지 직선거리")
blind = stats["사각지대"]
st.caption("점 크기는 직선거리에 비례합니다. 사각지대 기준값은 두지 않습니다.")
st.caption(MAP_TILE_NOTICE)
tabs = st.tabs(["가장 가까운 1등급 병원", "가장 가까운 빅5급 병원"])
for tab, col, label in zip(tabs, ["일등급까지_km", "빅5급까지_km"], ["1등급 병원", "빅5급 병원"]):
    with tab:
        part = [r for r in blind if r[col] is not None]
        if not part:
            st.info(f"가장 가까운 {label}까지 거리를 계산할 수 있는 시군구가 없습니다")
            continue
        render_region_map(part, col, item)
        far = sorted(part, key=lambda r: r[col], reverse=True)
        st.write(f"{label}까지 먼 시군구 순")
        st.dataframe([{"시도": r["시도명"], "시군구": r["시군구명"], "직선거리(km)": round(r[col], 1),
                       "지도": region_map_url(r["시도명"], r["시군구명"])} for r in far],
                     column_config={"지도": st.column_config.LinkColumn(display_text="카카오맵")},
                     hide_index=True, width="stretch", height=min(10, len(far)) * 35 + 38)
        if len(part) < len(blind):
            st.caption(f"대표 위치가 없거나 계산할 수 없는 시군구 {len(blind) - len(part)}곳은 뺐습니다.")

# 4) 요양 자리 (요양원 입소 정원, 건보공단 장기요양기관 시설 현황)
st.subheader("요양 자리")
DASH = "—"
rank = ltc_supply_ranking(conn, 20)
excl = ltc_ranking_exclusions(conn)
if not rank:
    st.info("고령 인구 자료가 있는 시군구의 요양 공급 값이 없습니다")
else:
    st.write("고령 인구 1천 명당 입소 정원이 낮은 시군구 20곳")
    st.dataframe([{"시도": r["시도명"], "시군구": r["시군구명"], "입소시설 수": r["입소시설수"],
                   "입소 정원": int(r["입소정원"]), "고령 인구 1천 명당 정원": round(r["고령천명당정원"], 1),
                   "총인구 1천 명당 정원": round(r["총인구천명당정원"], 2),
                   "A등급 정원 비율(2025년 평가, %)": DASH if r["A정원비율"] is None else round(r["A정원비율"] * 100, 1),
                   "요양병원 1등급 수": r["요양병원1등급수"]} for r in rank], hide_index=True, width="stretch")
sido_all = ltc_sido_supply(conn)
sido = [r for r in sido_all if r["대응누락수"] == 0 and r["고령없음수"] == 0 and r["고령천명당정원"] is not None]
if sido:
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar([r["시도명"] for r in sido], [r["고령천명당정원"] for r in sido], color="#5d6d7e")
    ax.set_ylabel("고령 인구 1천 명당 입소 정원")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    st.pyplot(fig)
    plt.close(fig)
st.caption(ELDERLY_BASIS_NOTE)
if excl["요양원없음"]:
    st.caption(f"요양원(입소시설)이 없는 시군구 {excl['요양원없음']}곳은 정원이 0이라 순위에서 뺐습니다(요양원 없음). 시도별 막대 그림은 시도 안 시군구를 모두 합해 계산하므로 이 시군구도 합에 들어 있습니다(정원 0).")
if excl["대응누락"]:
    st.caption("일부 기관의 시군구를 확인하지 못해 순위에서 뺐습니다: 해당 시도의 시군구 " + f"{excl['대응누락']}곳.")
no_match = [r["시도명"] for r in sido_all if r["대응누락수"] > 0]
no_elderly = [r["시도명"] for r in sido_all if r["대응누락수"] == 0 and (r["고령없음수"] > 0 or r["고령천명당정원"] is None)]
if no_match:
    st.caption("시도별 막대 그림에서 뺀 시도(시군구를 확인하지 못한 기관이 있음): " + ", ".join(no_match))
if no_elderly:
    st.caption("시도별 막대 그림에서 뺀 시도(고령 인구가 빈 시군구가 있음): " + ", ".join(no_elderly))
footer()
