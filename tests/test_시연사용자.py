"""sql/08_시연사용자.sql을 hospital_test에서 실행해 본다(명세서 문장 18, 32)."""
from db import SQL_DIR, execute, query, run_sql_file


def test_demo_user_sql_inserts_three_users(schema_db):
    # 거주시군구코드 외래키를 맞추려고 시험용 시군구 3행을 먼저 넣는다(시도 110000은 02_코드입력.sql에 있다).
    for code in ("260002", "360300", "110016"):
        execute(schema_db, "INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명) VALUES (%s, '110000', '시험구')", (code,))
    path = SQL_DIR / "08_시연사용자.sql"
    assert path.read_text(encoding="utf-8").splitlines()[0].startswith("-- 쓰임: P11 ")
    assert run_sql_file(schema_db, path) == 3
    rows = query(schema_db, "SELECT 사용자번호, 이름, 거주시군구코드 FROM 사용자 ORDER BY 사용자번호")
    assert rows == [
        {"사용자번호": 1, "이름": "시연사용자1", "거주시군구코드": "260002"},
        {"사용자번호": 2, "이름": "시연사용자2", "거주시군구코드": "360300"},
        {"사용자번호": 3, "이름": "시연사용자3", "거주시군구코드": "110016"},
    ]
