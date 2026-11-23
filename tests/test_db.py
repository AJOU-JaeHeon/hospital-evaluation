from db import run_sql_file, query, insert_many, execute

def test_run_sql_file_executes_each_statement(empty_db, tmp_path):
    f = tmp_path / "t.sql"
    f.write_text("-- 주석\nCREATE TABLE 시험 (번호 INT PRIMARY KEY, 이름 VARCHAR(20));\n"
                 "INSERT INTO 시험 VALUES (1, '가;나');\n", encoding="utf-8")
    assert run_sql_file(empty_db, f) == 2
    assert query(empty_db, "SELECT 이름 FROM 시험 WHERE 번호=%s", (1,)) == [{"이름": "가;나"}]

def test_insert_many_binds_quotes_safely(empty_db):
    execute(empty_db, "CREATE TABLE 시험 (번호 INT PRIMARY KEY, 이름 VARCHAR(50))")
    rows = [(1, "O'Brien"), (2, "x'); DROP TABLE 시험; --")]
    assert insert_many(empty_db, "시험", ["번호", "이름"], rows) == 2
    got = [r["이름"] for r in query(empty_db, "SELECT 이름 FROM 시험 ORDER BY 번호")]
    assert got == ["O'Brien", "x'); DROP TABLE 시험; --"]

def test_insert_many_batches(empty_db):
    execute(empty_db, "CREATE TABLE 시험 (번호 INT PRIMARY KEY)")
    assert insert_many(empty_db, "시험", ["번호"], [(i,) for i in range(12)], batch=5) == 12
