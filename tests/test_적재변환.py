import pandas as pd
import pytest
from 적재 import 적재_실행
from 적재.적재_실행 import build_eval_rows, build_disease_rows, build_sggu_rows, build_child_rows

def test_build_eval_rows_splits_repeating_group():
    recs = [{"ykiho": "A", "asmGrd12": 1, "asmGrd19": "3.0", "asmGrd16": 0, "asmGrd01": "등급제외"},
            {"ykiho": "Z", "asmGrd12": "2"}]
    rows, ex = build_eval_rows(recs, {"A"})
    assert sorted(rows) == [("A","01","등급제외",None), ("A","12","등급",1), ("A","19","등급",3)]
    assert ex["값0"] == 1 and ex["병원없음"] == 1


def test_missing_sources_stop_before_database(monkeypatch, tmp_path):
    monkeypatch.setattr(적재_실행, "HIRA_DIR", tmp_path)
    monkeypatch.setattr(적재_실행, "connect", lambda *_: pytest.fail("DB에 연결하면 안 됩니다"))
    with pytest.raises(FileNotFoundError, match="DB 변경 전에 중단"):
        적재_실행.main(["--yes"])

def test_build_disease_rows_separates_national():
    df = pd.DataFrame({"상병코드": ["C18","C18"], "요양기관소재지": ["계","서울"], "심사년도": ["2025","2025"],
                       "환자수": ["100","50"], "내원일수": ["10","5"], "요양급여비용총액_천원": ["7","3"]})
    sido, nat = build_disease_rows(df)
    assert sido == [("C18","110000",2025,50,5,3)] and nat == [("C18",2025,100,10,7)]

def test_build_child_rows_drops_unknown_hospital():
    df = pd.DataFrame({"암호화요양기호": ["A","Z"], "진료과목코드": ["04","04"], "과목별 전문의수": ["2","3"]})
    rows, ex = build_child_rows(df, {"A"}, "진료과목")
    assert rows == [("A","04",2)] and ex["병원없음"] == 1

def test_build_sggu_rows_unifies_old_gwangju_code():
    hosp = pd.DataFrame({"시도코드": ["240000","360000","360000"], "시군구코드": ["240001","360801","360801"],
                         "시군구코드명": ["광주동구"]*3, "좌표(Y)": ["35.1","35.2","35.3"], "좌표(X)": ["126.9"]*3})
    assert build_sggu_rows(hosp) == [("360801","240000","광주동구",None,35.2,126.9)]
