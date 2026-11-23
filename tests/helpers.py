"""테스트 보조 함수."""
from db import execute, query


def add_hospital(conn, 병원키, 위도, 경도, 시군구코드="110001", 종별코드="11", 병원명=None):
    """병원 한 행을 넣는다. 시도·종별·시군구가 없으면 시험용 행을 만든다."""
    if not query(conn, "SELECT 1 FROM 시도 WHERE 시도코드='110000'"):
        execute(conn, "INSERT INTO 시도 VALUES ('110000','서울')")
    if not query(conn, "SELECT 1 FROM 종별 WHERE 종별코드=%s", (종별코드,)):
        execute(conn, "INSERT INTO 종별 VALUES (%s,'시험종별')", (종별코드,))
    if not query(conn, "SELECT 1 FROM 시군구 WHERE 시군구코드=%s", (시군구코드,)):
        execute(conn, "INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명) VALUES (%s,'110000','시험구')",
                (시군구코드,))
    execute(conn,
            "INSERT INTO 병원 (병원키, 병원명, 종별코드, 시군구코드, 위도, 경도, 위치) "
            "VALUES (%s,%s,%s,%s,%s,%s, ST_GeomFromText(CONCAT('POINT(', %s, ' ', %s, ')'), 4326))",
            (병원키, 병원명 or 병원키, 종별코드, 시군구코드, 위도, 경도, 위도, 경도))
