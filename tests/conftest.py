import sys
from pathlib import Path

# 05_구현을 import 경로에 추가한다(from 설계.검사 import ...)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from db import connect, run_sql_file, SQL_DIR

_open_conns = []


@pytest.fixture(autouse=True)
def no_gemini_credentials(monkeypatch):
    """DB 시험에서 .env를 읽어도 실제 LLM 인증 정보가 자동 시험으로 넘어오지 않는다."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setattr("앱.llm.load_dotenv", lambda *a, **k: False)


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


@pytest.fixture
def schema_db(empty_db):
    """empty_db에 01_DDL.sql, 02_코드입력.sql, 04_뷰.sql, 09_LLM뷰.sql을 적용한 연결."""
    run_sql_file(empty_db, SQL_DIR / "01_DDL.sql")
    run_sql_file(empty_db, SQL_DIR / "02_코드입력.sql")
    run_sql_file(empty_db, SQL_DIR / "04_뷰.sql")
    run_sql_file(empty_db, SQL_DIR / "09_LLM뷰.sql")
    return empty_db


@pytest.fixture
def sample_db(schema_db):
    """schema_db에 tests/fixtures/소규모.sql을 얹은 연결(질의 시험용)."""
    run_sql_file(schema_db, Path(__file__).resolve().parent / "fixtures" / "소규모.sql")
    return schema_db
