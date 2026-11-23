"""앱이 함께 쓰는 DB 연결 하나. 로컬 시연에서 한 사람이 쓰는 것을 가정한다."""
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect  # noqa: E402


@st.cache_resource
def _open(db_name):
    return connect(db_name)


def get_conn():
    """캐시한 연결을 돌려준다. 돌려주기 전에 ping으로 끊긴 연결을 다시 잇는다.
    DB 이름은 환경변수 DB_NAME(없으면 .env)이다. 테스트는 hospital_test로 정한다."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    conn = _open(os.environ["DB_NAME"])
    conn.ping(reconnect=True)
    return conn
