"""웹앱 화면 경로가 DB를 부르지 않는지와 안내 문구를 확인한다."""
import html
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from 앱 import 문구

ROOT = Path(__file__).resolve().parent.parent
JS_FILES = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "웹" / "static" / "js").glob("*.js"))}
JS_NAMES = ["basemap.js", "common.js", "detail.js", "favorites.js", "find.js", "hidden.js", "home.js", "map.js", "parents.js", "regional.js", "transit.js"]
APP_JS = "\n".join(JS_FILES.values())
APP_CSS = (ROOT / "웹" / "static" / "app.css").read_text(encoding="utf-8")
HOME_CSS = (ROOT / "웹" / "static" / "home.css").read_text(encoding="utf-8")
PAGES = ["/", "/찾기", "/병원/A", "/부모님", "/관심", "/우수병원", "/지역돌봄"]


@pytest.fixture
def client():
    """DB를 일부러 막는다. 화면 경로가 DB를 부르면 시험이 깨진다."""
    from 웹.main import app
    from 웹.의존 import get_db

    def boom():
        raise AssertionError("화면 경로가 DB를 불렀습니다")
    app.dependency_overrides[get_db] = boom
    yield TestClient(app)
    app.dependency_overrides.clear()


def body(client, path):
    r = client.get(path)
    assert r.status_code == 200, path
    assert r.headers["content-type"].startswith("text/html")
    return r.text


def esc(text):
    """Jinja 자동 이스케이프가 만드는 글자. 큰따옴표는 속성이 아닌 본문에서는 그대로 두므로 html.escape와 같다."""
    return html.escape(text, quote=True)


def test_home_has_location_notice_and_two_links(client):
    page = body(client, "/")
    assert esc(문구.LOCATION_NOTICE) in page
    assert 'href="/찾기"' in page and 'href="/부모님"' in page
    assert 문구.DISCLAIMER in html.unescape(page) and 문구.SOURCE_NOTICE in html.unescape(page)


def test_home_order(client):
    main = re.search(r"<main.*?</main>", body(client, "/"), re.S).group(0)
    marks = ['id="home-title"', 'id="home-search-form"', 'id="home-search-submit"',
             'id="ask-title"', 'id="ask-log"', 'id="ask-input"', 'id="ask-submit"',
             'id="home-preview"', 'class="home-choices"', 'id="home-topic-links"', 'id="guide-title"']
    spots = [main.find(m) for m in marks]
    assert -1 not in spots and spots == sorted(spots), list(zip(marks, spots))
    box = re.search(r"<textarea[^>]*>", main).group(0)
    assert 'rows="3"' in box and 'maxlength="300"' in box
    assert main.count('class="ask-example"') >= 2


def test_home_has_memory_note_and_gemini_notice(client):
    page = body(client, "/")
    assert "질문마다 따로 답합니다. 앞 질문은 기억하지 않습니다." in page
    assert "질문은 Gemini에 전송됩니다. 개인정보는 입력하지 마세요." in page
    assert "이름, 연락처, 진료기록, 위치 좌표는 입력하지 마세요." in page
    assert esc(문구.GEMINI_DATA_NOTICE) in page


def test_home_direct_search_submits_only_public_search_conditions(client):
    page = body(client, "/")
    form = re.search(r'<form id="home-search-form"[^>]*>.*?</form>', page, re.S).group()
    assert 'action="/찾기"' in form and 'method="get"' in form
    assert re.findall(r'<select[^>]* name="([^"]+)" required', form) == ["sido", "sggu", "item"]
    assert form.count('class="krds-form-select medium"') == 3
    assert 'href="/찾기?origin=loc"' in page


def test_care_tab_is_renamed(client):
    for path in PAGES:
        nav = re.search(r"<nav[^>]*>(.*?)</nav>", body(client, path), re.S).group(1)
        assert "요양원 찾기" in nav and "요양기관 찾기" not in nav, path


def test_finder_takes_item_from_address(client):
    assert 'data-item="16"' in body(client, "/찾기?item=16")
    assert 'data-item="&#34;&gt;&lt;b&gt;"' in body(client, "/찾기?item=%22%3E%3Cb%3E")


def test_find_page_has_picker_and_fallback(client):
    page = body(client, "/찾기")
    for el in ('id="sido"', 'id="sggu"', 'id="chips"', 'id="all-items"', 'id="radius"', 'id="locate"', 'id="loc-msg"'):
        assert el in page, el
    assert 'aria-live="polite"' in page            # 위치 실패 안내가 읽히는 자리
    assert esc(문구.LOCATION_NOTICE) in page       # 허용 창 전에 보인다
    assert "가까운 순" in page
    assert esc(문구.DISCLAIMER) in page
    # 위치가 막혔을 때의 동작은 tests/test_웹_js.py(find_geo_denied 등)가 jsc로 돌려 본다


def test_find_radius_choices(client):
    page = body(client, "/찾기")
    select = re.search(r'<select id="radius"[^>]*>(.*?)</select>', page, re.S).group(1)
    assert re.findall(r'<option value="([^"]*)">([^<]+)</option>', select) == [
        ("", "전체"), ("1", "1km"), ("10", "10km"), ("50", "50km"), ("100", "100km"),
    ]


def test_hidden_hospitals_footer_has_disclaimer(client):
    page = body(client, "/우수병원")
    footer = re.search(r"<footer\b.*?</footer>", page, re.S).group(0)
    assert esc(문구.DISCLAIMER) in footer


def test_web_has_only_in_scope_public_data_controls(client):
    """신규 화면이나 검색·예약 입력이 생겼는지 본다. 기존 빈자리 문의 안내는 화면에 남긴다."""
    for path in PAGES:
        main = re.search(r"<main\b.*?</main>", body(client, path), re.S).group(0)
        assert not re.search(r"<(?:input|img|picture|iframe|dialog)\b", main), path
        text_controls = re.findall(r"<(?:form|textarea)\b[^>]*>", main)
        assert len(text_controls) == (3 if path == "/" else 0), path
        if path == "/":
            assert [re.search(r' id="([^"]+)"', tag).group(1) for tag in text_controls] == [
                "home-search-form", "ask-form", "ask-input",
            ]
        assert not re.search(r"<(?:button|a)\b[^>]*>[^<]*(?:병원명 검색|가격|빈자리|리뷰|예약|광고)[^<]*</", main), path

    controls = re.findall(r"el\(\s*['\"](?:form|input|textarea|img|picture|iframe|dialog)['\"][^\n]*", APP_JS)
    assert controls == ["el('input', { type: 'checkbox' });", "el('input', { type: 'search' });", "el('input', { type: 'number' });"]
    assert not re.search(r"\b(?:alert|confirm|prompt)\s*\(|\.showModal\s*\(", APP_JS)
    routes = re.findall(r"(?:getJson|postJson)\(\s*['\"](/api/[^'\"]+)['\"]", APP_JS)
    assert set(routes) <= {"/api/items", "/api/sido", "/api/sido/", "/api/sggu/", "/api/hospitals/",
                           "/api/hidden-hospitals", "/api/near", "/api/near-sggu", "/api/hospital-matches", "/api/ask", "/api/regional-care?item=",
                           "/api/ltc-comparison?", "/api/outpatient-flow", "/api/explain/comparison",
                           "/api/explain/hospital", "/api/explain/ltc", "/api/transit/status", "/api/transit/origins", "/api/transit/compare"}


def test_parents_page_has_copy_constants(client):
    page = body(client, "/부모님")
    for name in ("GRADE_DIFF_NOTE", "VACANCY_NOTE", "CYCLE_NOTE", "DEMENTIA_NOTE", "ELDERLY_BASIS_NOTE",
                 "SOURCE_NOTE"):
        assert esc(getattr(문구, name)) in page, name
    assert 'id="sido"' in page and 'id="sggu"' in page and 'id="locate"' in page
    assert page.rstrip().count(esc(문구.SOURCE_NOTE)) >= 1
    assert "요양원" in page and "요양병원" in page


def test_discharge_care_keeps_the_region_explicit(client):
    page = body(client, "/부모님?care=discharge")
    assert "<title>퇴원 후 돌봄 · 병원평가</title>" in page
    assert 'id="sido"' in page and 'id="sggu"' in page and 'id="locate"' not in page
    for kind in ("homes", "hosp", "home"):
        assert f'id="discharge-{kind}"' in page
        assert f'id="discharge-{kind}-help" class="card discharge-guide" hidden' in page
    assert 'id="discharge-office" data-district="250004" class="discharge-office" hidden' in page
    assert 'href="tel:042-251-4423"' in page
    assert f'href="{문구.DISCHARGE_CONTACTS_URL}"' in page
    assert f'href="{esc(문구.DISCHARGE_ROSTER_URL)}"' in page
    assert 'id="discharge-home"' not in body(client, "/부모님")


def test_regional_care_links_and_escapes_public_filters(client):
    page = body(client, "/지역돌봄?item=18&sido=250000")
    assert 'data-item="18" data-sido="250000" data-items="01,18,19"' in page
    assert 'id="regional-unknown"' in page and 'aria-controls="regional-list"' in page
    assert 'data-sido="&#34;&gt;&lt;b&gt;"' in body(client, "/지역돌봄?sido=%22%3E%3Cb%3E")
    discharge = body(client, "/부모님?care=discharge&sido=250000&sggu=250004")
    assert 'data-discharge="true" data-sido="250000" data-sggu="250004"' in discharge
    assert 'id="regional-care-link" class="btn" href="/지역돌봄"' in discharge


def test_parents_page_has_far_warning_text(client):
    page = body(client, "/부모님")
    head, tail = 문구.LOCATION_FAR.split("{거리}")
    assert head and tail
    assert head in page or head in APP_JS
    assert tail in page or tail in APP_JS
    # 50km 이상일 때만 보이는 동작은 tests/test_웹_js.py(parents_far, parents_near)가 본다


def test_parents_page_has_both_diff_sources(client):
    page = body(client, "/부모님")
    assert "<details" in page
    for sentence, source in 문구.DIFF_SENTENCES:
        assert esc(sentence) in page
        assert esc(source) in page
    assert len(문구.DIFF_SENTENCES) == 3


def test_detail_page_has_ai_button_and_no_hospital_data_inline(client):
    page = body(client, "/병원/A")
    assert "AI 설명 보기" in page and 'id="explain-btn"' in page
    assert 'data-key="A"' in page                   # 키만 넘기고 병원 정보는 API로 받는다
    assert 'id="detail"' in page
    assert "관심 목록에 담기" in page
    assert esc(문구.DISCLAIMER) in page
    # 병원 이름·주소·등급 같은 값이 HTML에 박혀 있지 않다
    assert "병원명" not in page and "축소점수" not in page


def test_detail_page_links_all_four_sections_and_ai_stays_in_analysis(client):
    page = body(client, "/병원/A")
    nav = re.search(r'<nav id="section-nav".*?</nav>', page, re.S).group()
    targets = re.findall(r'href="#([^"]+)"', nav)
    assert targets == ["grades", "facility", "model", "visit"]
    for target in targets:
        section = re.search(rf'<section id="{target}"[^>]*>', page).group()
        assert 'hidden' not in section and 'tabindex="-1"' in section
    assert page.index('<section id="model"') < page.index('id="explain-btn"') < page.index('<section id="visit"')
    assert 'id="profile-map"' in page and 'id="map-fallback"' in page


def test_detail_page_escapes_key(client):
    page = body(client, '/병원/%22%3E%3Cb%3Ex')
    assert '"><b>x' not in page and "<b>x" not in page
    assert "&gt;" in page or "&#34;" in page


def test_favorites_page_has_list_and_no_server_save(client):
    page = body(client, "/관심")
    assert 'id="fav-hospitals"' in page and 'id="fav-ltc"' in page
    assert esc(문구.DISCLAIMER) in page
    assert "이 브라우저" in page


def test_favorites_empty_box_has_two_buttons(client):
    page = body(client, "/관심")
    box = re.search(r'<div id="fav-empty".*?</div>\s*</div>', page, re.S).group(0)
    assert re.findall(r'<a class="btn[^"]*" href="([^"]+)">([^<]+)</a>', box) == [("/찾기", "병원 찾기"), ("/부모님", "요양원 찾기")]
    assert "관심 목록은 이 브라우저에만 저장하고 서버로 보내지 않습니다." in page


def test_every_page_embeds_copy_equal_to_constants(client):
    want = json.loads(json.dumps({k: v for k, v in vars(문구).items() if k.isupper()}, ensure_ascii=False))
    for path in PAGES:
        page = body(client, path)
        m = re.search(r'<script type="application/json" id="copy">(.*?)</script>', page, re.S)
        assert m, path
        assert json.loads(m.group(1)) == want, path
        assert "<" not in m.group(1)                # 스크립트 상자를 닫을 수 있는 글자가 없다


def test_pages_use_mobile_viewport(client):
    for path in PAGES:
        page = body(client, path)
        head = page.split("</head>")[0]
        assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in head, path
        assert '<html lang="ko"' in page, path


def test_every_page_has_bottom_nav_with_four_tabs(client):
    for path in PAGES:
        page = body(client, path)
        nav = re.search(r"<nav[^>]*>(.*?)</nav>", page, re.S).group(1)
        assert nav.count("<a ") == 4, path
        for href in ('href="/"', 'href="/찾기"', 'href="/부모님"', 'href="/관심"'):
            assert href in nav, (path, href)
        assert nav.count('aria-current="page"') == 1, path


def test_static_files_are_served(client):
    for name in JS_NAMES:
        assert client.get("/static/js/" + name).status_code == 200, name
    r = client.get("/static/app.css")
    assert r.status_code == 200 and "prefers-color-scheme: dark" in r.text


def test_percent_encoded_paths_work(client):
    assert client.get("/%EC%B0%BE%EA%B8%B0").status_code == 200
    assert client.get("/%EB%B6%80%EB%AA%A8%EB%8B%98").status_code == 200
    assert client.get("/%EA%B4%80%EC%8B%AC").status_code == 200


def test_static_js_list_is_complete():
    """아래 정적 시험이 읽는 파일 목록이 비거나 빠지지 않았는지 확인한다."""
    static = ROOT / "웹" / "static"
    assert sorted(JS_FILES) == JS_NAMES and all(JS_FILES.values())
    found = {p.relative_to(static).as_posix() for p in static.rglob("*.js") if "vendor" not in p.parts}
    assert found == {"sw.js"} | {"js/" + name for name in JS_NAMES}


def test_static_js_never_uses_inner_html():
    for name in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert name not in APP_JS, name


def test_favorites_use_local_storage_only():
    assert "localStorage" in APP_JS
    # POST는 위치·복합 검색·설명·질문·통원 조회에 쓴다. 통원 요청에는 선택한 두 병원만 보낸다.
    posts = re.findall(r"postJson\(\s*['\"`]([^'\"`]+)['\"`]", APP_JS)
    assert set(posts) <= {"/api/near", "/api/near-sggu", "/api/hospital-matches", "/api/explain/hospital", "/api/explain/ltc", "/api/ask",
                          "/api/transit/origins", "/api/transit/compare", "/api/explain/comparison"}, posts
    assert not re.search(r"method\s*:\s*['\"](PUT|DELETE|PATCH)", APP_JS)
    methods = re.findall(r"method\s*:\s*['\"](\w+)", APP_JS)
    assert methods == ["POST"], methods             # fetch를 부르는 곳은 postJson 한 곳
    for line in APP_JS.splitlines():
        if re.search(r"fetch\(|postJson\(|getJson\(", line):
            assert not re.search(r"fav|관심", line), line


def test_js_does_not_leak_coordinates():
    assert "console." not in APP_JS
    assert "alert(" not in APP_JS
    # 좌표는 JSON 본문에만: 주소 문자열에 lat·lon을 붙이지 않는다
    assert not re.search(r"['\"`][^'\"`]*[?&]\s*(lat|lon)", APP_JS)
    assert not re.search(r"\+\s*(lat|lon)\b", APP_JS)


def test_css_has_dark_mode_and_big_tap_targets():
    assert "prefers-color-scheme: dark" in APP_CSS
    assert ":root" in APP_CSS and "var(--" in APP_CSS
    assert "min-height: 44px" in APP_CSS or "min-height:44px" in APP_CSS
    assert not re.search(r"text-decoration\s*:\s*line-through", APP_CSS)


def test_css_hidden_attribute_always_wins():
    """display를 가진 규칙(fieldset.seg 등)이 hidden 속성을 이기지 못하게 하는 전역 규칙."""
    assert re.search(r"\[hidden\]\s*\{\s*display:\s*none\s*!important\s*;?\s*\}", APP_CSS)
    # hidden으로 시작하는 요소가 템플릿에 실제로 있다(규칙이 필요한 상황)
    assert any("hidden>" in p.read_text(encoding="utf-8") for p in (ROOT / "웹" / "templates").glob("*.html"))


def test_large_text_toggle_present(client):
    for path in PAGES:
        header = re.search(r"<header.*?</header>", body(client, path), re.S).group(0)
        button = re.search(r'<button[^>]*id="large-text"[^>]*>큰 글씨</button>', header)
        assert button and 'aria-pressed="false"' in button.group(0) and 'type="button"' in button.group(0), path
    assert "'큰글씨'" in JS_FILES["common.js"]
    assert re.search(r'html\[data-large="1"\]\s*\{\s*font-size', APP_CSS)


def test_css_uses_three_text_levels():
    """글자 크기는 제목·본문·보조 세 단계다. 큰 첫 제목(clamp)과 뿌리 글자 크기만 예외다."""
    levels = dict(re.findall(r"--fs-(title|body|sub):\s*([\d.]+)rem", APP_CSS))
    assert set(levels) == {"title", "body", "sub"} and float(levels["body"]) >= 1
    sizes = re.findall(r"(?<![\w-])font-size:\s*([^;}]+)", APP_CSS)
    plain = [s.strip() for s in sizes if not s.strip().startswith(("clamp(", "var(--fs-"))]
    assert len(sizes) > 20 and all(s.endswith("%") for s in plain), plain
    # px로 고정한 글자는 큰 글씨가 키우지 못한다
    assert not re.search(r"font(-size)?\s*:[^;}]*\dpx", APP_CSS)


def test_home_shortcuts_have_large_targets_and_real_routes(client):
    nav = re.search(r'<nav class="home-choices".*?</nav>', body(client, "/"), re.S).group(0)
    links = re.findall(r'<a class="home-choice" href="([^"]+)">.*?<strong>([^<]+)</strong>', nav, re.S)
    assert links == [("/부모님", "요양원 찾기"), ("/지역돌봄", "지역 의료·돌봄 비교"),
                     ("/우수병원", "숨은 우수병원"), ("/관심", "관심 목록")]
    for path, _ in links:
        assert client.get(path).status_code == 200
    assert re.search(r"\.home-choice\s*\{[^}]*min-height:\s*44px", HOME_CSS)


def test_all_pages_use_krds_components_and_font_with_attribution(client):
    shared = ("/static/vendor/krds/tokens.css", "/static/vendor/krds/components.css", "/static/app.css")
    for path in PAGES:
        page = body(client, path)
        assert all(page.count(f'href="{asset}"') == 1 for asset in shared), path
        assert 'href="/static/vendor/locale/theme.css"' not in page, path
        assert ('href="/static/home.css"' in page) == (path == "/"), path
        assert all('class="krds-form-select medium"' in tag for tag in re.findall(r"<select\b[^>]*>", page)), path
        assert "https://www.figma.com/community/file/1452915208095182951/krds-v1-0-0" in page, path
        assert "https://creativecommons.org/licenses/by/4.0/" in page, path
    assert all(client.get(asset).status_code == 200 for asset in (*shared, "/static/home.css"))
    assert "Pretendard GOV" in APP_CSS
    font = client.get("/static/vendor/krds/PretendardGOV-Regular.subset.woff2")
    assert font.status_code == 200 and font.content[:4] == b"wOF2"


def test_favorites_link_uses_the_tab_name(client):
    page = body(client, "/관심")
    assert "요양원 찾기" in page and "요양기관 찾기" not in page


def test_marker_stays_centered_on_its_hospital_coordinates():
    rule = re.search(r"\.hospital-map-pin\s*\{([^}]*)}", APP_CSS).group(1)
    assert "width: 44px" in rule and "height: 44px" in rule and "transform:" not in rule
    assert "element: node, anchor: 'center'" in JS_FILES["map.js"]


def test_map_attribution_present(client):
    page = body(client, "/찾기")
    notice_pair = re.escape(esc(문구.LOCATION_NOTICE)) + r'</p>\s*<p class="note">' + re.escape(esc(문구.MAP_TILE_NOTICE))
    assert re.search(notice_pair, page)
    assert "/static/js/basemap.js" in page and "leaflet" not in page
    assert "attributionControl: { compact: false }" in JS_FILES["basemap.js"]
    # 주소의 조건으로 바로 결과에 들어와도 지도 옆에서 타일 서버 안내를 본다
    area = page.split('id="map-area"')[1].split('id="map-status"')[0]
    assert esc(문구.MAP_TILE_NOTICE) in area
    assert f'<p id="map-note" class="note" hidden>{esc(문구.MAP_FAILED)}</p>' in page
    assert "referrerPolicy: 'strict-origin'" in JS_FILES["basemap.js"]


@pytest.mark.parametrize("path", PAGES)
def test_only_map_pages_load_local_library(client, monkeypatch, path):
    monkeypatch.setenv("NAVER_MAPS_CLIENT_ID", "unused-test-setting")
    page = body(client, path)
    assert "unused-test-setting" not in page and 'data-naver-client-id=' not in page
    embeds_map = path in {"/찾기", "/병원/A", "/부모님"}
    assert ('/static/vendor/maplibre/maplibre-gl.js' in page) == embeds_map
    assert ('/static/vendor/maplibre/maplibre-gl.css' in page) == embeds_map
    assert 'src="https://oapi.map.naver.com' not in page


def test_map_popup_uses_text_only():
    code = JS_FILES["map.js"]
    assert ".setDOMContent(el('span'" in code and "element: node" in code
    assert ".setHTML(" not in code
    assert not re.search(r"localStorage|console\.|fetch\(", code)


def test_results_state_gives_first_screen_to_results(client):
    """결과 상태에서는 제목 영역을 화면에서만 감추고(제목은 남는다), 우수병원 링크는 결과 안에도 있다."""
    page = body(client, "/찾기")
    assert "<h1>질환별 병원 찾기</h1>" in page
    results = page.split('<section id="results"')[1].split("</section>")[0]
    assert 'href="/우수병원"' in results
    hide = re.search(r"main:has\(#results:not\(\[hidden\]\)\) > \.page-intro, main:has\(#view:not\(\[hidden\]\)\) > \.page-intro \{([^}]*)\}", APP_CSS)
    assert hide and "clip-path" in hide.group(1) and "display: none" not in hide.group(1)
    assert re.search(r"\.find-layout \.find-map \{ height: clamp\(12rem, 34vh, 20rem\); \}", APP_CSS)


def test_home_question_uses_full_width_on_phones():
    """작은 화면에서는 질문 입력과 전송 버튼을 한 열씩 놓는다."""
    phone = HOME_CSS.split("@media (max-width: 600px) {")[1].split("@media")[0]
    assert ".home-search-form { grid-template-columns: repeat(2, minmax(0, 1fr))" in phone
    assert ".home-ask-body .ask-compose { grid-template-columns: minmax(0, 1fr)" in phone


def _folded_by_id(page):
    """id가 있는 요소와 안내 문단이 <details> 안에 있는지 센다."""
    from html.parser import HTMLParser

    class Parser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.depth, self.ids, self.text = 0, {}, {True: "", False: ""}

        def handle_starttag(self, tag, attrs):
            if tag == "details":
                self.depth += 1
            if dict(attrs).get("id"):
                self.ids[dict(attrs)["id"]] = self.depth > 0

        def handle_endtag(self, tag):
            if tag == "details":
                self.depth -= 1

        def handle_data(self, data):
            self.text[self.depth > 0] += data

    parser = Parser()
    parser.feed(page.split("<main")[1].split("</main>")[0])
    return parser


def test_care_notes_present(client):
    page = body(client, "/부모님")
    assert "<title>요양원 찾기 · 병원평가</title>" in page and "부모님 모실 곳" not in page
    parsed = _folded_by_id(page)
    for name in ("GRADE_DIFF_NOTE", "VACANCY_NOTE", "CYCLE_NOTE", "LTC_HISTORY_NOTE", "DEMENTIA_NOTE",
                 "LTC_RATIO_NOTE", "ELDERLY_BASIS_NOTE", "SUPPLY_A_RATIO_NOTE", "SUPPLY_UNMATCHED_NOTE",
                 "GEMINI_EXPLAIN_NOTICE"):
        assert getattr(문구, name) in parsed.text[True], name        # 접되 없애지 않는다
    assert 문구.LOCATION_NOTICE in parsed.text[False]
    for name in ("homes-info", "supply-info", "hosp-info", "status", "loc-msg", "basis", "far"):
        assert parsed.ids[name] is False, name                       # 시군구 확인 실패 안내는 접지 않는다
    assert parsed.ids["supply-grid"] and parsed.ids["grade-diff"]
    assert page.index('id="homes-list"') < page.index('id="supply-sec"') < page.index('id="diff"')
    assert "/static/js/basemap.js" in page and "leaflet" not in page
    picker = page.split('id="pick-box"')[1].split('id="loc-msg"')[0]
    notice_pair = re.escape(esc(문구.LOCATION_NOTICE)) + r'</p>\s*<p class="note">' + re.escape(esc(문구.MAP_TILE_NOTICE))
    assert re.search(notice_pair, picker)
    assert esc(문구.MAP_TILE_NOTICE) in page.split('id="hosp-map-area"')[1].split('id="map-status"')[0]
    assert f'<p id="map-note" class="note" hidden>{esc(문구.MAP_FAILED)}</p>' in page
