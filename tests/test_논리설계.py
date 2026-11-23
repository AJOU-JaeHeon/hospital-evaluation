from 설계.render import render_rules_md, render_table_spec_md
from 설계.draw_schema import schema_rows

SPEC = [{"테이블": "병원_진료과목", "속성": "병원키", "데이터타입": "VARCHAR(100)", "널허용": "N", "기본값": "",
         "기본키": "PK", "외래키": "병원.병원키", "제약조건": "ON DELETE CASCADE", "문장번호": "3"},
        {"테이블": "병원_진료과목", "속성": "전문의수", "데이터타입": "INT", "널허용": "N", "기본값": "",
         "기본키": "", "외래키": "", "제약조건": "0 이상", "문장번호": "3"}]

def test_render_table_spec_md_uses_textbook_columns():
    md = render_table_spec_md(SPEC)
    assert "| 테이블 이름 | 병원_진료과목 |" in md
    assert "| 속성 이름 | 데이터 타입 | 널 허용 여부 | 기본값 | 기본키 | 외래키 | 제약조건 |" in md

def test_render_rules_md_lists_unused_rules():
    md = render_rules_md([{"릴레이션": "병원", "규칙": "1", "원천": "병원", "설명": ""}])
    assert md.index("STEP 1)") < md.index("STEP 5)")
    assert "규칙 4" in md and "적용할 필요가 없음" in md
    assert "다중 값 속성이 없으므로 규칙 5는 적용할 필요가 없음" in md

def test_schema_rows_marks_pk_and_fk():
    assert schema_rows(SPEC) == [("병원_진료과목", [("병원키", True, True), ("전문의수", False, False)])]
