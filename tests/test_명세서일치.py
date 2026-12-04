from db import query, ROOT
from 설계.검사 import read_csv

SPEC = read_csv(ROOT / "설계" / "05_테이블명세서.csv")

def norm_type(t):
    t = t.upper().replace(" ", "")
    return "TINYINT(1)" if t == "BOOLEAN" else t

def test_columns_match_table_spec(schema_db):
    rows = query(schema_db, "SELECT c.table_name t, c.column_name c, c.column_type ty, c.is_nullable n, c.column_key k "
                            "FROM information_schema.columns c JOIN information_schema.tables t "
                            "ON t.table_schema=c.table_schema AND t.table_name=c.table_name "
                            "WHERE c.table_schema='hospital_test' AND t.table_type='BASE TABLE' "
                            "ORDER BY c.table_name, c.ordinal_position")
    got = {(r["t"], r["c"]): r for r in rows}
    assert set(got) == {(s["테이블"], s["속성"]) for s in SPEC}
    for s in SPEC:
        r = got[(s["테이블"], s["속성"])]
        assert norm_type(s["데이터타입"]) == r["ty"].upper().replace(" ", ""), s
        assert ("YES" if s["널허용"] == "Y" else "NO") == r["n"], s
        assert (s["기본키"] == "PK") == (r["k"] == "PRI"), s
    db_order, spec_order = {}, {}
    for r in rows:
        db_order.setdefault(r["t"], []).append(r["c"])
    for s in SPEC:
        spec_order.setdefault(s["테이블"], []).append(s["속성"])
    assert db_order == spec_order        # 열 순서 = 명세서 행 순서

def test_foreign_keys_match_table_spec(schema_db):
    rows = query(schema_db, "SELECT table_name t, column_name c, referenced_table_name rt, referenced_column_name rc "
                            "FROM information_schema.key_column_usage "
                            "WHERE table_schema='hospital_test' AND referenced_table_name IS NOT NULL")
    assert {(r["t"], r["c"], f'{r["rt"]}.{r["rc"]}') for r in rows} == \
           {(s["테이블"], s["속성"], s["외래키"]) for s in SPEC if s["외래키"]}

def test_fk_indexes_named(schema_db):
    pk = {}
    for s in SPEC:
        if s["기본키"] == "PK":
            pk.setdefault(s["테이블"], []).append(s["속성"])
    # 외래키는 (테이블, 참조 테이블)마다 열 묶음으로 본다. 묶음이 기본키의 앞 열과 같으면
    # 기본키 인덱스가 외래키 인덱스를 겸하므로 이름 붙은 인덱스를 따로 두지 않는다
    # (맨 앞 열 하나짜리 외래키, 요양평가_영역점수의 4열 복합 외래키).
    groups = {}
    for s in SPEC:
        if s["외래키"]:
            groups.setdefault((s["테이블"], s["외래키"].split(".")[0]), []).append(s["속성"])
    want = set()
    for (t, _), cols in groups.items():
        if cols == pk[t][:len(cols)]:
            continue
        want |= {f"fk_{t}_{c}" for c in cols}
    rows = query(schema_db, "SELECT DISTINCT index_name i FROM information_schema.statistics "
                            "WHERE table_schema='hospital_test' AND LEFT(index_name, 3)='fk_'")
    assert len(want) == 20 and {r["i"] for r in rows} == want    # 병원 쪽 15 + 장기요양 5

def test_delete_rules_match_table_spec(schema_db):
    rows = query(schema_db, "SELECT k.table_name t, k.column_name c, r.delete_rule d "
                            "FROM information_schema.referential_constraints r "
                            "JOIN information_schema.key_column_usage k "
                            "ON k.constraint_schema=r.constraint_schema AND k.constraint_name=r.constraint_name "
                            "AND k.table_name=r.table_name "
                            "WHERE r.constraint_schema='hospital_test'")
    got = {(r["t"], r["c"]): r["d"] for r in rows}
    want = {(s["테이블"], s["속성"]): ("CASCADE" if "ON DELETE CASCADE" in s["제약조건"] else "RESTRICT")
            for s in SPEC if s["외래키"]}
    assert got == want
