"""외부 주소 링크와 Streamlit 지역 지도 입력을 확인한다."""
from urllib.parse import unquote, urlparse

import streamlit as st

from 앱 import 지도


def test_region_link_searches_the_public_name_once():
    url = urlparse(지도.region_map_url("대전", "대전동구"))
    assert (url.scheme, url.netloc, url.query) == ("https", "map.kakao.com", "")
    assert unquote(url.path) == "/link/search/대전 동구"
    assert 지도.region_map_url("대전", "동구") == url.geturl()


def test_region_component_uses_distance_for_radius(monkeypatch):
    called = {}

    def component(name, **definition):
        called["definition"] = definition
        return lambda **mounted: called.update(mounted)

    monkeypatch.setattr(st.components.v2, "component", component)
    rows = [{"대표위도": 36, "대표경도": 127, "거리": 4.5, "unused": "private"},
            {"대표위도": None, "대표경도": 127, "거리": 1}]
    지도.render_region_map(rows, "거리", "01")
    assert called["data"] == {"points": [[36.0, 127.0, 450.0]]}
    assert "mountBasemap" in called["definition"]["js"] and "distanceCircle" in called["definition"]["js"]
    assert ".maplibregl-map" in called["definition"]["css"]
