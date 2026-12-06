"""설치 파일과 서비스 워커가 관리하는 요청 범위를 확인한다."""
import json
import struct
import subprocess

import pytest
from fastapi.testclient import TestClient

from 웹.main import app
from test_웹_js import JSC

client = TestClient(app)


def test_manifest_fields():
    response = client.get("/manifest.webmanifest")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/manifest+json")
    manifest = response.json()
    assert manifest["name"] and manifest["short_name"]
    assert manifest["theme_color"] == "#154e90"
    assert manifest["start_url"] == "/" and manifest["display"] == "standalone"
    assert {icon["sizes"] for icon in manifest["icons"]} == {"192x192", "512x512"}
    for icon in manifest["icons"]:
        size = tuple(map(int, icon["sizes"].split("x")))
        image = client.get(icon["src"])
        assert image.status_code == 200
        assert image.headers["content-type"] == icon["type"] == "image/png"
        assert image.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", image.content[16:24]) == size


def test_base_links_manifest_and_registers_sw():
    page = client.get("/").text
    assert 'rel="manifest" href="/manifest.webmanifest"' in page
    assert "serviceWorker.register('/sw.js')" in page
    worker = client.get("/sw.js")
    assert worker.status_code == 200 and "javascript" in worker.headers["content-type"]


@pytest.mark.skipif(JSC is None, reason="jsc 실행 파일 없음")
def test_sw_never_caches_api(tmp_path):
    worker = client.get("/sw.js")
    assert worker.status_code == 200
    setup = """
    const handlers = {};
    const self = {location: {origin: 'http://localhost:8000'},
                  addEventListener(name, fn) { handlers[name] = fn; }};
    const cache = {addAll(urls) { print(JSON.stringify(urls)); }};
    const caches = {open: async () => cache};
    const fetch = async () => ({ok: true});
    """
    check = """
    handlers.install({waitUntil() {}});
    for (const [method, url] of [
        ['GET', self.location.origin + '/static/app.css'],
        ['GET', self.location.origin + '/api/health'],
        ['POST', self.location.origin + '/api/near'],
        ['POST', self.location.origin + '/api/explain/hospital'],
        ['GET', self.location.origin + '/static/app.css?query=private'],
        ['GET', 'https://other.example/static/app.css'],
        ['GET', self.location.origin + '/']
    ]) {
        let intercepted = false;
        handlers.fetch({request: {method, url}, respondWith() {intercepted = true;}});
        print(intercepted);
    }
    """
    script = tmp_path / "worker.js"
    script.write_text(setup + worker.text + check, encoding="utf-8")
    result = subprocess.run([JSC, str(script)], capture_output=True, text=True,
                            check=True, timeout=10).stdout.splitlines()
    cached = json.loads(result.pop())
    assert set(cached) == {"/static/" + name for name in [
        "app.css", "home.css", "js/common.js", "js/home.js", "js/find.js", "js/detail.js",
        "js/parents.js", "js/favorites.js", "js/hidden.js", "js/recommend.js", "js/map.js", "js/regional.js",
        "js/basemap.js", "vendor/maplibre/maplibre-gl.js", "vendor/maplibre/maplibre-gl.css",
        "vendor/krds/tokens.css", "vendor/krds/components.css", "vendor/krds/ico_angle.svg",
        "vendor/krds/PretendardGOV-Regular.subset.woff2", "vendor/krds/PretendardGOV-Medium.subset.woff2",
        "vendor/krds/PretendardGOV-Bold.subset.woff2",
        "icon-192.png", "icon-512.png",
    ]}
    assert result == ["true"] + ["false"] * 6


@pytest.mark.skipif(JSC is None, reason="jsc 실행 파일 없음")
def test_sw_does_not_cache_tiles(tmp_path):
    worker = client.get("/sw.js").text
    script = tmp_path / "tiles.js"
    script.write_text("""
    const handlers = {};
    const self = {location: {origin: 'http://localhost:8000'}, addEventListener(n, f) { handlers[n] = f; }};
    """ + worker + """
    for (const url of ['https://tiles.openfreemap.org/styles/positron',
                       'https://tiles.openfreemap.org/planet/example/14/13935/6387.pbf']) {
        let intercepted = false;
        handlers.fetch({request: {method: 'GET', url}, respondWith() { intercepted = true; }});
        print(intercepted);
    }
    """, encoding="utf-8")
    result = subprocess.run([JSC, str(script)], capture_output=True, text=True, check=True, timeout=10)
    assert result.stdout.splitlines() == ["false", "false"]
