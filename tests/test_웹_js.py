"""웹/static/js의 스크립트를 macOS jsc(JavaScriptCore 셸)로 돌리는 시험. 가짜 DOM과 가짜 fetch는 tests/js/stub.js.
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
JS_DIR = ROOT / "웹" / "static" / "js"
TEMPLATES = {"home": "home.html", "hidden": "우수병원.html", "find": "찾기.html", "detail": "병원.html",
             "parents": "부모님.html", "favorites": "관심.html", "regional": "지역돌봄.html"}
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


def page_scripts(template: str) -> list[Path]:
    base = (ROOT / "웹" / "templates" / "base.html").read_text(encoding="utf-8")
    names = re.findall(r'<script src="/static/js/(\w+)\.js" defer></script>', base + template)
    assert names[:1] == ["common"] and (len(names) == 2 or names[1:] in (
        ["basemap", "map", "transit", "find"], ["basemap", "map", "parents"], ["basemap", "map", "detail"],
        ["transit", "favorites"])), names
    return [JS_DIR / f"{n}.js" for n in names]


def build(scenario: Path) -> str:
    text = scenario.read_text(encoding="utf-8")
    page = re.search(r"^// page: (\w+)", text, re.M).group(1)
    config, run = text.split("//--run\n")
    src = (ROOT / "웹" / "templates" / TEMPLATES[page]).read_text(encoding="utf-8")
    base = (ROOT / "웹" / "templates" / "base.html").read_text(encoding="utf-8")
    ids = [(m.group(1), m.group(3), bool(re.search(r"\bhidden\b", m.group(0))))
           for m in re.finditer(r'<(\w+)([^>]*?)\bid="([^"]+)"[^>]*>', base + src)] + [("script", "copy", False)]
    copy = {k: v for k, v in vars(문구).items() if k.isupper()}
    head = f"var __IDS = {json.dumps(ids)}; var __COPY = {json.dumps(copy, ensure_ascii=False)}; var __PAGE = {json.dumps(page)};\n"
    # 브라우저처럼 파일마다 따로 읽는다. 읽는 목록과 순서는 템플릿의 script 태그를 따른다
    skip = re.findall(r"^// skip: (\w+)", text, re.M)  # 못 받은 스크립트 파일을 흉내낸다
    app = "".join(f"load({json.dumps(str(p))});\n" for p in page_scripts(src) if p.stem not in skip)
    tail = "\n" + run + "\nrun().then(() => print('SCENARIO-OK')).catch((e) => print('SCENARIO-FAIL ' + e.message));\n"
    return head + config + "\n" + (JS / "stub.js").read_text(encoding="utf-8") + "\n" + app + tail


@pytest.mark.parametrize("path", sorted(JS_DIR.glob("*.js")), ids=lambda p: p.stem)
def test_app_js_compiles(path):
    out = subprocess.run([JSC, "-e", f'new Function(read({json.dumps(str(path))})); print("ok")'],
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "ok", out.stdout + out.stderr


@pytest.mark.parametrize("template", sorted((ROOT / "웹" / "templates").glob("*.html")), ids=lambda p: p.stem)
def test_page_scripts_load_without_other_pages(template, tmp_path):
    """화면마다 common.js와 자기 파일만 읽는다. 다른 화면 파일의 이름을 쓰면 브라우저에서 깨진다."""
    if template.name == "base.html":
        return
    own = page_scripts(template.read_text(encoding="utf-8"))[1:]
    declared = re.compile(r"^(?:async )?(?:function|const|let|class) (\w+)", re.M)
    code = "".join(p.read_text(encoding="utf-8") for p in (JS_DIR / "common.js", *own))
    others = {name for p in JS_DIR.glob("*.js") if p not in (*own, JS_DIR / "common.js")
              for name in declared.findall(p.read_text(encoding="utf-8"))}
    assert others
    assert not [n for n in sorted(others) if re.search(rf"(?<![.\w]){n}\b(?!:)", code)]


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
            "detail_503", "find_422", "find_empty_list", "shell_storage_throws"} <= names


def test_item_groups_cover_all_codes(tmp_path):
    """전체 보기 묶음에 모든 항목코드가 한 번씩 들어간다. 묶음에 없는 코드(앞으로 생기는 코드 포함)는 그 밖이다."""
    codes = [f"{n:02d}" for n in range(1, 25)] + ["99"]
    scenario = tmp_path / "groups_source.js"
    scenario.write_text(f"""// page: find
var CODES = {json.dumps(codes)};
var __routes = p => p === '/api/items' ? [200, CODES.map(c => ({{ 항목코드: c, 항목명: 'n' + c }}))] : [200, []];
//--run
async function run() {{
  await __ticks();
  const groups = {{}};
  for (const g of $('all-items').find(n => n.className === 'item-group')) {{
    groups[g.children[0].textContent] = g.find(n => n.tag === 'button').map(b => b.dataset.code).join(',');
  }}
  eq(JSON.stringify(Object.keys(groups)), JSON.stringify(['암', '심뇌혈관', '호흡기', '수술·중환자', '그 밖']), 'groups');
  eq(groups['암'], '12,13,14,15', 'cancer');
  eq(groups['심뇌혈관'], '01,06', 'heart');
  eq(groups['호흡기'], '16,17,18', 'lung');
  eq(groups['수술·중환자'], '05,19,20,21', 'surgery');
  eq(Object.values(groups).join(',').split(',').sort().join(','), CODES.join(','), 'every code once');
  eq($('chips').find(n => n.tag === 'button').map(b => b.dataset.code).join(','), '12,13,14,15,18,01', 'chips');
}}
""", encoding="utf-8")
    script = tmp_path / "groups.js"
    script.write_text(build(scenario), encoding="utf-8")
    out = subprocess.run([JSC, str(script)], capture_output=True, text=True, timeout=60)
    assert "SCENARIO-OK" in out.stdout, out.stdout + out.stderr
