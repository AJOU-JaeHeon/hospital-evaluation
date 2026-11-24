import csv, shutil
from pathlib import Path
from 설계.검사 import check_design, read_requirements

EX = Path(__file__).parent / "fixtures" / "설계_예시"

def copy_example(tmp_path):
    d = tmp_path / "설계"; shutil.copytree(EX, d); return d

def edit_csv(path, fn):
    with open(path, encoding="utf-8-sig") as f:
        r = csv.DictReader(f); fields = r.fieldnames; rows = list(r)
    rows = fn(rows)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

def test_valid_example_has_no_errors(tmp_path):
    assert check_design(copy_example(tmp_path)) == []

def test_read_requirements_groups():
    req = read_requirements(EX / "01_요구사항명세서.md")
    assert req[3][0] == "병원" and req[4][0] == "화면"

def test_unknown_sentence_number_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "05_테이블명세서.csv", lambda rs: [r | {"문장번호": "99"} if r["속성"] == "병원명" else r for r in rs])
    assert any(e.startswith("C1:") for e in check_design(d))

def test_unreferenced_requirement_reported_but_screen_exempt(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "02_개체속성.csv", lambda rs: [r for r in rs if r["명사"] != "전문의수"])
    edit_csv(d / "02_관계.csv", lambda rs: [r | {"문장번호": "1"} for r in rs])
    errs = check_design(d)
    assert any(e.startswith("C2:") and "3" in e for e in errs) and not any(e.startswith("C2:") and "4" in e for e in errs)

def test_nm_relation_without_rule2_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "04_변환규칙.csv", lambda rs: [r for r in rs if r["규칙"] != "2"])
    assert any(e.startswith("C5:") for e in check_design(d))

def test_key_attribute_not_pk_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "05_테이블명세서.csv", lambda rs: [r | {"기본키": ""} if (r["테이블"], r["속성"]) == ("병원", "병원키") else r for r in rs])
    assert any(e.startswith("C7:") for e in check_design(d))

def test_column_not_in_attributes_reported(tmp_path):
    d = copy_example(tmp_path)
    extra = {"테이블": "병원", "속성": "전화번호", "데이터타입": "VARCHAR(20)", "널허용": "Y", "기본값": "",
             "기본키": "", "외래키": "", "제약조건": "", "문장번호": "1"}
    edit_csv(d / "05_테이블명세서.csv", lambda rs: rs + [extra])
    assert any(e.startswith("C7:") and "전화번호" in e for e in check_design(d))

def test_relation_table_missing_fk_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "05_테이블명세서.csv", lambda rs: [r | {"외래키": ""} if (r["테이블"], r["속성"]) == ("병원_진료과목", "과목코드") else r for r in rs])
    assert any(e.startswith("C8:") for e in check_design(d))

def test_sentence_without_source_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "01_추적표.csv", lambda rs: [r for r in rs if r["문장번호"] != "2"])
    assert any(e.startswith("C10:") for e in check_design(d))

def test_reflected_requirement_not_traced_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "01_원요구.csv", lambda rs: [r | {"처리결과": "반영", "사유": ""} if r["원요구ID"] == "R05" else r for r in rs])
    assert any(e.startswith("C11:") for e in check_design(d))

def test_screen_sentence_without_process_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "01_처리요구.csv", lambda rs: [r | {"문장번호": "3"} for r in rs])
    assert any(e.startswith("C12:") for e in check_design(d))

def test_infeasible_requirement_reflected_reported(tmp_path):
    d = copy_example(tmp_path)
    edit_csv(d / "01_원천대응.csv", lambda rs: [r | {"판정": "없음"} if r["원요구ID"] == "R01" else r for r in rs])
    assert any(e.startswith("C13:") for e in check_design(d))

def test_vague_word_reported_but_grade_ok(tmp_path):
    d = copy_example(tmp_path); f = d / "01_요구사항명세서.md"
    t = f.read_text(encoding="utf-8")
    f.write_text(t.replace("병원명을 가진다.", "병원명과 1등급 요약을 가진다."), encoding="utf-8")
    assert not any(e.startswith("C14:") for e in check_design(d))
    f.write_text(t.replace("병원명을 가진다.", "병원명 등을 가진다."), encoding="utf-8")
    assert any(e.startswith("C14:") for e in check_design(d))
