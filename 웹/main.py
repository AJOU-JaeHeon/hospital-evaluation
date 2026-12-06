"""모바일 웹앱 서버(FastAPI). 질의는 앱/질의.py의 함수를 그대로 쓴다."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from fastapi.templating import Jinja2Templates  # noqa: E402
from pymysql.err import InterfaceError, OperationalError  # noqa: E402

from 앱 import 문구  # noqa: E402
from 앱.의사결정 import PRESETS  # noqa: E402
from 앱.질의 import REGIONAL_CARE_ITEMS  # noqa: E402
from 앱.자연어 import EXAMPLES  # noqa: E402
from 웹.api import router  # noqa: E402
from 웹.의존 import DbUnavailable, get_db  # noqa: E402

DB_DOWN = "데이터베이스에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요."

app = FastAPI(title="병원평가 웹앱")
app.include_router(router)


async def _db_down(request, exc):
    """DB 오류 문구에는 호스트·계정이 들어 있을 수 있어 본문에 싣지 않는다. 다른 예외는 잡지 않는다."""
    return JSONResponse({"ok": False, "message": DB_DOWN}, status_code=503)


for _exc in (DbUnavailable, OperationalError, InterfaceError):
    app.add_exception_handler(_exc, _db_down)


async def _invalid(request, exc):
    """422는 틀린 위치(loc)만 알린다. 기본 응답은 보낸 값(input)을 되돌려 주므로 좌표가 반사된다."""
    errors = [{"loc": [str(p) for p in e.get("loc", ())], "message": "값이 올바르지 않습니다"}
              for e in exc.errors()]
    return JSONResponse({"ok": False, "message": "요청 값이 올바르지 않습니다", "errors": errors},
                        status_code=422)


app.add_exception_handler(RequestValidationError, _invalid)


@app.get("/api/health")
def health(conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT 1 AS ok")
        row = cur.fetchone()
    return {"ok": bool(row and row["ok"] == 1)}


# ===== 화면. 화면 경로는 DB를 부르지 않는다. 데이터는 브라우저의 자바스크립트가 /api로 가져온다. =====
WEB = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=WEB / "templates")  # 자동 이스케이프는 .html에서 켜져 있다
templates.env.policies["json.dumps_kwargs"] = {"sort_keys": True, "ensure_ascii": False}  # tojson이 한글을 그대로 둔다
app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(WEB / "static/manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(WEB / "static/sw.js", media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


def copy_constants() -> dict:
    """앱/문구.py의 안내 문구 전부. 템플릿과 자바스크립트는 이 값만 쓰고 글자를 다시 적지 않는다."""
    return {k: v for k, v in vars(문구).items() if k.isupper()}


def page(request: Request, name: str, active: str, **extra):
    context = {"c": copy_constants(), "active": active, **extra}
    return templates.TemplateResponse(request, name, context)


@app.get("/")
def home(request: Request):
    examples = ("대구 북구 근처에서 위암 평가가 좋은 병원을 찾고 싶어",
                EXAMPLES[2], "대전 동구에 A등급 요양원이 어디 있어?",
                EXAMPLES[1])
    return page(request, "home.html", "home", examples=examples)


@app.get("/찾기")
def find(request: Request, item: str = "", sido: str = "", sggu: str = "", scope: str = "",
         sort: str = "", radius: str = "", origin: str = "", items: str = ""):
    return page(request, "찾기.html", "find", item=item, items=items, sido=sido, sggu=sggu,
                scope=scope, sort=sort, radius=radius, origin=origin)


@app.get("/우수병원")
def hidden_hospitals_page(request: Request, item: str = "", sido: str = ""):
    return page(request, "우수병원.html", "find", item=item, sido=sido)


@app.get("/추천")
def recommend_page(request: Request, item: str = "12", sido: str = "", sggu: str = "", preset: str = "balanced"):
    return page(request, "추천.html", "find", item=item, sido=sido, sggu=sggu, preset=preset, presets=PRESETS)


@app.get("/병원/{hospital_key}")
def hospital_page(request: Request, hospital_key: str):
    return page(request, "병원.html", "find", hospital_key=hospital_key)


@app.get("/부모님")
def parents(request: Request, care: str = "", sido: str = "", sggu: str = ""):
    return page(request, "부모님.html", "parents", discharge=care == "discharge", sido=sido, sggu=sggu)


@app.get(문구.REGIONAL_CARE_PATH)
def regional_care(request: Request, item: str = "", sido: str = ""):
    return page(request, "지역돌봄.html", "parents", item=item, sido=sido, items=REGIONAL_CARE_ITEMS)


@app.get("/관심")
def favorites(request: Request):
    return page(request, "관심.html", "favorites")
