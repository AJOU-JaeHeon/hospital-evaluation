"""웹 요청마다 쓰는 의존성. 연결은 한 요청 안에서 한 번 열고 응답 뒤 닫는다."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import db  # noqa: E402


class DbUnavailable(Exception):
    """DB에 연결하지 못했다. 메시지와 원인에 호스트·계정이 들어가지 않는다."""


def get_db():
    """DB 이름은 환경변수 DB_NAME(없으면 .env). 앱/연결.py와 같은 방식으로 .env를 읽는다."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    name = os.environ["DB_NAME"]
    try:
        conn = db.connect(name)
    except Exception:
        # 원래 예외(호스트·계정이 든 문구)는 잇지 않는다.
        raise DbUnavailable("db connect failed") from None
    try:
        yield conn
    finally:
        conn.close()
