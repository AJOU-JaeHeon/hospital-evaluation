"""DB 연결과 SQL 실행 도우미. 값은 항상 %s 바인딩으로 넣는다."""
import os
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
