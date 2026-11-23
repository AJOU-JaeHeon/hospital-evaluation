from db import query, execute
from helpers import add_hospital

def test_seoul_ratio_view(schema_db):
    execute(schema_db, "INSERT INTO 질병통계 VALUES ('C18','110000',2025,50,5,3)")
    execute(schema_db, "INSERT INTO 질병통계_전국 VALUES ('C18',2025,200,10,7)")
    r = query(schema_db, "SELECT 서울비율 FROM v_질환별_서울진료비율 WHERE 상병코드='C18' AND 연도=2025")
    assert float(r[0]["서울비율"]) == 25.0

def test_big5_level_view_uses_min_of_big5(schema_db):
    for k, s in [("B1", 1.0), ("B2", 1.4), ("X", 1.1), ("Y", 0.9)]:
        add_hospital(schema_db, k, 37.5, 127.0)
        execute(schema_db, "INSERT INTO 병원품질점수 (병원키,모델버전,원점수,축소점수,평가항목수) VALUES (%s,'q1-20261118',%s,%s,10)", (k, s, s))
    execute(schema_db, "INSERT INTO 비교기준병원 VALUES ('빅5','B1'),('빅5','B2')")
    keys = {r["병원키"] for r in query(schema_db, "SELECT 병원키 FROM v_빅5급병원")}
    assert keys == {"B1", "B2", "X"}

def test_view_regional_first_grade_lists_all_sido(schema_db):
    r = query(schema_db, "SELECT COUNT(DISTINCT 시도코드) n FROM v_시도별_1등급_인구대비 WHERE 항목코드='12'")
    assert r[0]["n"] == 17
