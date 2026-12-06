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


def _connection(connect):
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    try:
        conn = connect(os.environ["DB_NAME"])
    except Exception:
        # 원래 예외(호스트·계정이 든 문구)는 잇지 않는다.
        raise DbUnavailable("db connect failed") from None
    try:
        yield conn
    finally:
        conn.close()


def get_db():
    """공개 데이터와 허용된 뷰의 구조를 읽는다."""
    yield from _connection(db.connect)


def get_transit(request):
    """서버에서만 쓰는 REST 키. 테스트는 앱에 외부 연결 대신 시험용 제공자를 둔다."""
    from dotenv import load_dotenv
    from 앱.통원 import KakaoTransit

    override = getattr(request.app.state, "transit_provider", None)
    if override is not None:
        return override
    load_dotenv(ROOT / ".env", override=False)
    return KakaoTransit(os.environ.get("KAKAO_REST_API_KEY", "").strip())


def get_reader_db():
    """생성된 SQL은 허용된 뷰만 볼 수 있는 읽기 전용 계정에서 실행한다."""
    yield from _connection(db.connect_reader)
