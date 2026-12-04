import json
from pathlib import Path

import pandas as pd
import pytest

from db import run_sql_file
from 분석.요양원_인력등급 import analyze, load_frame, render_report
from 적재.장기요양_적재 import load_ltc

FIX = Path(__file__).resolve().parent / "fixtures"
L1, L2, L6 = "11111000001", "11111000002", "11111000010"


@pytest.fixture
def ltc(sample_db, tmp_path):
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, FIX / "장기요양_소규모.xlsx", tmp_path)
    return sample_db


def test_load_frame_2025_only(ltc):
    df = load_frame(ltc)
    assert list(df.columns) == ["기관코드", "등급", "요양보호사당정원", "간호인력당정원", "사회복지사유무", "의사유무",
                                "입소정원", "유형", "설립주체", "시도코드"]
    assert set(df["기관코드"]) == {L1, L2, L6}                 # 2021년만 있는 기관과 재가 평가는 들어오지 않는다
    assert df.set_index("기관코드").loc[L2, "등급"] == "B"
    assert df.set_index("기관코드").loc[L1, "등급"] == "A"
    assert pd.isna(df.set_index("기관코드").loc[L2, "간호인력당정원"])   # 간호 0명은 결측, 0이 아니다


def test_analyze_baseline():
    df = pd.DataFrame({"기관코드": [f"X{i}" for i in range(6)], "등급": ["A"] * 6,
                       "요양보호사당정원": [2.0, 3.0, None, 2.5, 4.0, 3.5], "간호인력당정원": [10.0] * 6,
                       "사회복지사유무": [1, 0, 1, 1, 0, 1], "의사유무": [0, 0, 1, 1, 0, 1],
                       "입소정원": [30, 40, 0, 50, 20, 60], "유형": ["A01"] * 6,
                       "설립주체": ["법인"] * 6, "시도코드": ["110000"] * 6})
    res = analyze(df)
    assert res["기준선정확도"] == 1.0 and res["모델정확도"] == 1.0
    assert res["대상수"] == 6 and res["결측수"] == 1


def test_report_says_not_causal():
    df = pd.DataFrame({"기관코드": [f"X{i}" for i in range(20)], "등급": list("AABBCCDDEE") * 2,
                       "요양보호사당정원": [float(i % 7 + 1) for i in range(20)],
                       "간호인력당정원": [float(i % 5 + 10) for i in range(20)],
                       "사회복지사유무": [i % 2 for i in range(20)], "의사유무": [i % 3 % 2 for i in range(20)],
                       "입소정원": [20 + i for i in range(20)], "유형": ["A01"] * 20,
                       "설립주체": ["법인"] * 20, "시도코드": ["110000"] * 20})
    text = render_report(analyze(df))
    assert "인과" in text and "20곳" in text
