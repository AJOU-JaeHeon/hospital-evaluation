"""app.js를 macOS jsc(JavaScriptCore 셸)로 돌리는 시험. 가짜 DOM과 가짜 fetch는 tests/js/stub.js.
jsc가 없으면 건너뛴다. 좌표는 stub.js의 고정 가짜 값뿐이고 출력하지 않는다."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from 앱 import 문구

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "tests" / "js"
TEMPLATES = {"find": "찾기.html", "detail": "병원.html", "parents": "부모님.html", "favorites": "관심.html"}
KNOWN = ["/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc",
         "/System/Library/Frameworks/JavaScriptCore.framework/Resources/jsc",
         "/usr/local/bin/jsc", "/opt/homebrew/bin/jsc"]


def find_jsc():
    found = shutil.which("jsc")
    if found:
        return found
    return next((p for p in KNOWN if Path(p).exists()), None)


JSC = find_jsc()
SCENARIOS = sorted((JS / "scenarios").glob("*.js"))
pytestmark = pytest.mark.skipif(JSC is None, reason="jsc(JavaScriptCore 셸)를 찾지 못했습니다. macOS에서만 돈다")


def build(scenario: Path) -> str:
    text = scenario.read_text(encoding="utf-8")
    page = re.search(r"^// page: (\w+)", text, re.M).group(1)
    config, run = text.split("//--run\n")
    src = (ROOT / "웹" / "templates" / TEMPLATES[page]).read_text(encoding="utf-8")
    ids = [(m.group(1), m.group(3), bool(re.search(r"\bhidden\b", m.group(0))))
           for m in re.finditer(r'<(\w+)([^>]*?)\bid="([^"]+)"[^>]*>', src)] + [("script", "copy", False)]
    copy = {k: v for k, v in vars(문구).items() if k.isupper()}
    head = f"var __IDS = {json.dumps(ids)}; var __COPY = {json.dumps(copy, ensure_ascii=False)}; var __PAGE = {json.dumps(page)};\n"
    app = (ROOT / "웹" / "static" / "app.js").read_text(encoding="utf-8")
    tail = "\n" + run + "\nrun().then(() => print('SCENARIO-OK')).catch((e) => print('SCENARIO-FAIL ' + e.message));\n"
    return head + config + "\n" + (JS / "stub.js").read_text(encoding="utf-8") + "\n" + app + tail


def test_app_js_compiles():
    out = subprocess.run([JSC, "-e", f'new Function(read({json.dumps(str(ROOT / "웹/static/app.js"))})); print("ok")'],
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "ok", out.stdout + out.stderr


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda p: p.stem)
def test_scenario(scenario, tmp_path):
    script = tmp_path / f"{scenario.stem}.js"
    script.write_text(build(scenario), encoding="utf-8")
    out = subprocess.run([JSC, str(script)], capture_output=True, text=True, timeout=60)
    assert "SCENARIO-OK" in out.stdout, out.stdout + out.stderr
    assert "35.1" not in out.stdout + out.stderr and "129" not in out.stdout + out.stderr  # 좌표는 출력하지 않는다


def test_scenarios_cover_required_cases():
    names = {p.stem for p in SCENARIOS}
    assert {"find_geo_denied", "detail_storage_throws", "favorites_corrupt_json", "favorites_wrong_type",
            "detail_503", "find_422", "find_empty_list"} <= names
