import sys
from pathlib import Path

# 05_구현을 import 경로에 추가한다(from 설계.검사 import ...)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from db import connect

_open_conns = []


@pytest.fixture
def empty_db():
    """빈 hospital_test DB 연결. 이전 연결을 먼저 닫아 DROP이 멈추지 않게 한다."""
    while _open_conns:
        try:
            _open_conns.pop().close()
        except Exception:
            pass
    admin = connect("hospital")  # hospital_app 권한이 있는 DB로 접속
    try:
        with admin.cursor() as cur:
            cur.execute("DROP DATABASE IF EXISTS hospital_test")
            cur.execute("CREATE DATABASE hospital_test CHARACTER SET utf8mb4 "
                        "COLLATE utf8mb4_0900_ai_ci")
        admin.commit()
    finally:
        admin.close()
    conn = connect("hospital_test")
    _open_conns.append(conn)
    yield conn
    try:
        conn.close()
    except Exception:
        pass
