import pandas as pd
import pytest

from db import query
from helpers import add_hospital
from 분석.품질점수 import MODEL_VERSION, save_results


def _item_code(conn):
    return query(conn, "SELECT 항목코드 FROM 평가항목 ORDER BY 항목코드 LIMIT 1")[0]["항목코드"]


def test_save_results_replaces_same_version(schema_db):
    add_hospital(schema_db, "H1", 37.5, 127.0)
    code = _item_code(schema_db)
    items = pd.DataFrame({"항목코드": [code], "항목평균": [2.0], "요인가중치": [-0.5]})
    save_results(schema_db, pd.DataFrame({"병원키": ["H1"], "원점수": [1.0], "축소점수": [0.8], "평가항목수": [5]}), items)
    save_results(schema_db, pd.DataFrame({"병원키": ["H1"], "원점수": [2.0], "축소점수": [1.5], "평가항목수": [6]}), items)
    r = query(schema_db, "SELECT 원점수 FROM 병원품질점수 WHERE 모델버전=%s", (MODEL_VERSION,))
    assert [x["원점수"] for x in r] == [2.0]


def test_save_results_rolls_back_on_failure(schema_db):
    add_hospital(schema_db, "H1", 37.5, 127.0)
    code = _item_code(schema_db)
    items = pd.DataFrame({"항목코드": [code], "항목평균": [2.0], "요인가중치": [-0.5]})
    good = pd.DataFrame({"병원키": ["H1"], "원점수": [1.0], "축소점수": [0.8], "평가항목수": [5]})
    save_results(schema_db, good, items)
    bad = pd.DataFrame({"병원키": ["H1", "없는병원"], "원점수": [9.0, 9.0], "축소점수": [9.0, 9.0], "평가항목수": [5, 5]})
    with pytest.raises(Exception):
        save_results(schema_db, bad, items)
    r = query(schema_db, "SELECT 원점수 FROM 병원품질점수 WHERE 모델버전=%s", (MODEL_VERSION,))
    assert [x["원점수"] for x in r] == [1.0]
    assert len(query(schema_db, "SELECT * FROM 품질모델_항목 WHERE 모델버전=%s", (MODEL_VERSION,))) == 1
