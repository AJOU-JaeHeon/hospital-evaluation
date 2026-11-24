from 설계.물리추정 import type_bytes, row_bytes, estimate_table, index_mb

def test_type_bytes():
    assert [type_bytes(t) for t in ["CHAR(6)", "VARCHAR(50)", "INT", "DECIMAL(9,6)", "POINT"]] == [6, 152, 4, 5, 25]

def test_row_bytes_and_estimate():
    spec = [{"테이블": "T", "데이터타입": "CHAR(10)"}, {"테이블": "T", "데이터타입": "VARCHAR(50)"},
            {"테이블": "T", "데이터타입": "INT"}]
    assert row_bytes(spec) == {"T": 166}
    assert estimate_table(spec, {"T": 100000}) == [{"테이블": "T", "예상레코드수": 100000,
                                                   "레코드크기_B": 166, "예상용량_MB": 15.8}]

def test_index_mb():
    spec = [{"테이블": "T", "속성": "k", "데이터타입": "CHAR(10)", "기본키": "PK"},
            {"테이블": "T", "속성": "c", "데이터타입": "INT", "기본키": ""}]
    assert index_mb(spec, {"T": 1048576}, "T", ["c"]) == 14.0               # (4 + 10) B × 1,048,576
    assert index_mb(spec, {"T": 1048576}, "T", ["c"], spatial=True) == 42.0  # (32 + 10) B
