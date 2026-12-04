"""지역 통계 지도와 주소 검색 링크."""
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "웹" / "static"
MAPLIBRE = STATIC / "vendor" / "maplibre"


def region_map_url(sido: str, district: str) -> str:
    # 행정구역 원본에는 '대전동구'처럼 시도 이름이 붙어 있는 행도 있다.
    name = district.removeprefix(sido).strip() or district
    return "https://map.kakao.com/link/search/" + quote(f"{sido} {name}", safe="")


def render_region_map(rows: list[dict], distance_column: str, item: str) -> None:
    """공개 시군구 좌표와 원 반지름(미터)을 브라우저의 지역 지도에 전달한다."""
    import streamlit as st

    points = [[float(row["대표위도"]), float(row["대표경도"]), float(row[distance_column]) * 100]
              for row in rows if row["대표위도"] is not None and row["대표경도"] is not None]
    scripts = (MAPLIBRE / "maplibre-gl.js", STATIC / "js" / "basemap.js", Path(__file__).with_name("지역지도.js"))
    component = st.components.v2.component(
        "hospital_region_map", js="\n".join(path.read_text(encoding="utf-8") for path in scripts),
        # 줄바꿈이 있어야 Streamlit이 압축된 CSS를 파일명으로 해석하지 않는다.
        css="/* MapLibre GL JS */\n" + (MAPLIBRE / "maplibre-gl.css").read_text(encoding="utf-8"),
        html='<div data-region-map style="height:420px;border-radius:.75rem" role="region" aria-label="시군구별 병원까지 직선거리 지도"></div>'
             '<p data-region-note role="status" hidden>지도를 열 수 없습니다. 아래 표에서 시군구별 거리를 확인하세요.</p>',
    )
    component(data={"points": points}, key=f"region_map_{distance_column}_{item}")
