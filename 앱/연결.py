"""앱이 함께 쓰는 DB 연결 하나. 로컬 시연에서 한 사람이 쓰는 것을 가정한다."""
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, connect_reader  # noqa: E402


def _alive(conn):
    """캐시한 연결이 살아 있는지 본다. False면 Streamlit이 버리고 새로 연다."""
    try:
        conn.ping(reconnect=False)
        return True
    except Exception:
        return False


@st.cache_resource(validate=_alive)
def _open(db_name):
    return connect(db_name)


def get_conn():
    """캐시한 연결을 돌려준다. 돌려줄 때마다 validate가 ping으로 살펴 끊겼으면 새로 연다.
    DB 이름은 환경변수 DB_NAME(없으면 .env)이다. 테스트는 hospital_test로 정한다."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    return _open(os.environ["DB_NAME"])


@st.cache_resource(validate=_alive)
def _open_reader(db_name):
    return connect_reader(db_name)


def get_reader_conn():
    """읽기 전용 계정(hospital_reader) 연결. 캐시하는 방식은 get_conn과 같다.
    계정이 없거나 비밀번호가 없으면 예외가 나므로 부르는 쪽이 잡는다(예외는 캐시되지 않는다)."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    return _open_reader(os.environ["DB_NAME"])
