"""모바일 웹앱 서버(FastAPI). 질의는 앱/질의.py의 함수를 그대로 쓴다."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pymysql.err import InterfaceError, OperationalError  # noqa: E402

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
