"""0_항목목록.sql / list_items: 1등급(또는 천식 양호) 병원이 1곳 이상인 항목만 나온다(명세서 문장 24)."""
from db import execute
from 앱.질의 import list_items


def test_list_items_only_items_with_first_grade(sample_db):
    # 소규모.sql: 항목 12는 1등급 3곳, 항목 16은 P의 양호 1곳. 나머지 항목은 평가 행이 없다.
    assert [r["항목코드"] for r in list_items(sample_db)] == ["12", "16"]


def test_list_items_drops_item_without_first_grade(sample_db):
    execute(sample_db, "DELETE FROM 병원_평가 WHERE 항목코드 = '16'")
    execute(sample_db, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES ('U','13','등급',3)")
    # 항목 13은 등급 3만 있어 1등급이 아니고, 항목 16은 평가 행이 없어졌다
    assert [r["항목코드"] for r in list_items(sample_db)] == ["12"]


def test_list_items_excludes_drug_indicators(sample_db):
    # 약제 처방 지표(07)는 1등급 병원이 있어도 화면 목록에서 뺀다
    execute(sample_db, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES ('U','07','등급',1)")
    assert "07" not in [r["항목코드"] for r in list_items(sample_db)]
