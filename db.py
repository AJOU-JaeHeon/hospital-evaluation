"""DB 연결과 SQL 실행 도우미. 값은 항상 %s 바인딩으로 넣는다."""
import argparse
import os
import sys
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

ROOT = Path(__file__).resolve().parent
SQL_DIR = ROOT / "sql"


def connect(database=None):
    """.env 값으로 연결한다. 이미 있는 환경변수가 .env보다 우선한다."""
    load_dotenv(ROOT / ".env", override=False)
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=database or os.environ["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


# LLM(자연어 질문 화면)에 보이는 뷰 8개(병원 6개, 요양원 2개). 읽기 전용 계정 hospital_reader는 이 뷰에만 SELECT, SHOW VIEW 권한을 가진다.
LLM_VIEWS = (
    "v_llm_병원",
    "v_llm_병원등급",
    "v_llm_품질점수",
    "v_시도별_1등급_인구대비",
    "v_질환별_서울진료비율",
    "v_빅5급병원",
    "v_llm_요양원",
    "v_llm_시군구_요양공급",
)


def connect_reader(database=None):
    """읽기 전용 계정(DB_READER_USER, 기본 hospital_reader)으로 연결한다. 비밀번호는 DB_READER_PASSWORD."""
    load_dotenv(ROOT / ".env", override=False)
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_READER_USER", "hospital_reader"),
        password=os.environ["DB_READER_PASSWORD"],
        database=database or os.environ["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def target_db_name():
    """.env의 DB_NAME(connect()가 기본으로 여는 DB 이름)."""
    load_dotenv(ROOT / ".env", override=False)
    return os.environ["DB_NAME"]


def require_yes(argv, warning):
    """argv에 --yes가 없으면 warning을 보이고 멈춘다(SystemExit 2). 지우거나 다시 쓰는 스크립트의 main()이 맨 먼저 부른다."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="아래 경고 내용을 확인하고 실행한다")
    args = parser.parse_args(argv)
    if not args.yes:
        print(warning, file=sys.stderr)
        print("계속하려면 --yes를 붙여 다시 실행한다.", file=sys.stderr)
        raise SystemExit(2)


def load_sql(relpath):
    return (SQL_DIR / relpath).read_text(encoding="utf-8")


def run_sql_file(conn, path):
    """-- 주석 줄을 빼고, 줄 끝 ; 기준으로 나눠 순서대로 실행한다."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    text = "\n".join(l for l in lines if not l.strip().startswith("--"))
    stmts, buf = [], []
    for line in text.split("\n"):
        buf.append(line)
        if line.rstrip().endswith(";"):
            stmts.append("\n".join(buf).strip().rstrip(";").strip())
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        stmts.append(tail)
    stmts = [s for s in stmts if s]
    with conn.cursor() as cur:
        for s in stmts:
            cur.execute(s)
    conn.commit()
    return len(stmts)


def query(conn, sql, params=None):
    """읽은 뒤 commit해 스냅샷과 메타데이터 잠금을 끝낸다."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = list(cur.fetchall())
    conn.commit()
    return rows


def execute(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        n = cur.rowcount
    conn.commit()
    return n


def insert_many(conn, table, columns, rows, batch=5000):
    """테이블·열 이름은 코드 상수만 받는다. 값은 %s로 바인딩한다."""
    cols = ",".join(f"`{c}`" for c in columns)
    marks = ",".join(["%s"] * len(columns))
    sql = f"INSERT INTO `{table}` ({cols}) VALUES ({marks})"
    total = 0
    with conn.cursor() as cur:
        for i in range(0, len(rows), batch):
            chunk = rows[i:i + batch]
            cur.executemany(sql, chunk)
            total += len(chunk)
    conn.commit()
    return total
