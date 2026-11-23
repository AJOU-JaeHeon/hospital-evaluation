import pymysql, pytest
from db import query, execute
from helpers import add_hospital

def test_code_inputs(schema_db):
    assert query(schema_db, "SELECT COUNT(*) n FROM 시도")[0]["n"] == 17
    assert query(schema_db, "SELECT 시도명 FROM 시도 WHERE 시도코드='240000'")[0]["시도명"] == "광주"
    assert query(schema_db, "SELECT COUNT(*) n FROM 평가항목")[0]["n"] == 22
    assert query(schema_db, "SELECT COUNT(*) n FROM 상병")[0]["n"] == 15
    assert query(schema_db, "SELECT 항목코드 FROM 상병 WHERE 상병코드='C19'")[0]["항목코드"] == "12"

@pytest.mark.parametrize("구분,등급,ok", [("등급",1,True),("등급",5,True),("등급",0,False),("등급",6,False),
                                         ("등급",None,False),("등급제외",None,True),("등급제외",3,False),
                                         ("양호",None,True)])
def test_grade_rules(schema_db, 구분, 등급, ok):
    add_hospital(schema_db, "H1", 37.57, 126.98)
    sql = "INSERT INTO 병원_평가 VALUES (%s,%s,%s,%s)"
    if ok:
        execute(schema_db, sql, ("H1", "12", 구분, 등급))
    else:
        with pytest.raises(pymysql.MySQLError):
            execute(schema_db, sql, ("H1", "12", 구분, 등급))

def test_duplicate_favorite_rejected(schema_db):
    add_hospital(schema_db, "H1", 37.57, 126.98)
    execute(schema_db, "INSERT INTO 사용자 (이름, 거주시군구코드) VALUES ('시험','110001')")
    execute(schema_db, "INSERT INTO 관심병원 (사용자번호, 병원키) VALUES (1,'H1')")
    with pytest.raises(pymysql.err.IntegrityError):
        execute(schema_db, "INSERT INTO 관심병원 (사용자번호, 병원키) VALUES (1,'H1')")

def test_delete_hospital_cascades(schema_db):
    add_hospital(schema_db, "H1", 37.57, 126.98)
    execute(schema_db, "INSERT INTO 병원_평가 VALUES ('H1','12','등급',1)")
    execute(schema_db, "DELETE FROM 병원 WHERE 병원키='H1'")
    assert query(schema_db, "SELECT COUNT(*) n FROM 병원_평가")[0]["n"] == 0

def test_delete_referenced_code_rejected(schema_db):
    add_hospital(schema_db, "H1", 37.57, 126.98)
    execute(schema_db, "INSERT INTO 진료과목 VALUES ('04','외과')")
    execute(schema_db, "INSERT INTO 병원_진료과목 VALUES ('H1','04',3)")
    with pytest.raises(pymysql.err.IntegrityError):
        execute(schema_db, "DELETE FROM 진료과목 WHERE 과목코드='04'")

def test_spatial_query_smoke(schema_db):
    add_hospital(schema_db, "IN", 37.575, 126.980)
    add_hospital(schema_db, "OUT", 37.400, 127.200)
    # POLYGON((lat1 lon1, lat1 lon2, lat2 lon2, lat2 lon1, lat1 lon1)) — SRID 4326은 (위도 경도) 순서
    poly = "POLYGON((37.5 126.9, 37.5 127.1, 37.7 127.1, 37.7 126.9, 37.5 126.9))"
    rows = query(schema_db, "SELECT 병원키 FROM 병원 WHERE MBRContains(ST_GeomFromText(%s, 4326), 위치)", (poly,))
    assert [r["병원키"] for r in rows] == ["IN"]
    d = query(schema_db, "SELECT ST_Distance_Sphere(a.위치, b.위치) d FROM 병원 a JOIN 병원 b "
                         "ON a.병원키='IN' AND b.병원키='OUT'")
    assert d[0]["d"] > 0
