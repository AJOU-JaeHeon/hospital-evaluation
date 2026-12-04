"""LLM SQL 정확도 측정 도구(Task 21) 시험. 네트워크를 쓰지 않는다. LLM은 가짜 함수다."""
from decimal import Decimal

import pytest

from db import LLM_VIEWS
from 분석 import LLM_정확도 as acc
from 앱.sql_검사 import check_llm_sql


def test_same_result_ignores_column_names_and_order():
    a = [{"x": 1, "y": "가"}, {"x": 2, "y": "나"}]
    b = [{"p": 2, "q": "나"}, {"p": 1, "q": "가"}]
    assert acc.same_result(a, b, ordered=False)
    assert not acc.same_result(a, [{"p": 1, "q": "가"}], ordered=False)
    # 다중집합: 같은 행이 몇 번 나오는지도 본다
    assert not acc.same_result([{"a": 1}, {"a": 1}], [{"a": 1}, {"a": 2}], ordered=False)


def test_same_result_respects_order_when_required():
    a = [{"x": 1}, {"x": 2}]
    b = [{"x": 2}, {"x": 1}]
    assert not acc.same_result(a, b, ordered=True)
    assert acc.same_result(a, a, ordered=True)


def test_same_result_float_tolerance():
    assert acc.same_result([{"v": Decimal("1.30")}], [{"v": 1.30001}], ordered=True)
    assert acc.same_result([{"v": 3}], [{"v": 3.0}], ordered=True)
    assert not acc.same_result([{"v": 1.3}], [{"v": 1.31}], ordered=True)
    assert not acc.same_result([{"v": None}], [{"v": 0}], ordered=True)


def test_questions_file_valid():
    qs = acc.load_questions()
    assert 20 <= len(qs) <= 40
    assert len({q["번호"] for q in qs}) == len(qs)
    for q in qs:
        assert q["질문"].strip() and q["출처"].strip()
        assert q["순서중요"] in (0, 1)
        assert check_llm_sql(q["정답SQL"], LLM_VIEWS) is None, q["번호"]
        if q["순서중요"]:
            assert "ORDER BY" in q["정답SQL"].upper(), q["번호"]


def _qs():
    return [
        {"번호": "T1", "질문": "병원은 몇 곳이야?", "정답SQL": "SELECT COUNT(*) FROM v_llm_병원", "순서중요": 0, "출처": "시험"},
        {"번호": "T2", "질문": "병원명을 보여 줘", "정답SQL": "SELECT 병원명 FROM v_llm_병원", "순서중요": 0, "출처": "시험"},
    ]


def test_evaluate_with_fake_llm(sample_db):
    qs = _qs()
    gold = {q["질문"]: q["정답SQL"] for q in qs}

    def right(system, user, schema, thinking=False):
        return {"sql": gold[user], "설명": "정답", "_usage": {"입력": 10, "캐시적중": 0, "출력": 5}, "_model": "fake"}

    res = acc.evaluate(sample_db, sample_db, qs, llm=right)
    assert [r["정답여부"] for r in res] == [True, True]
    assert res[0]["토큰"] == 15 and res[0]["모델"] == "fake" and res[0]["LLM_SQL"] == gold[qs[0]["질문"]]

    def wrong(system, user, schema, thinking=False):
        sql = "SELECT COUNT(*) + 1 FROM v_llm_병원" if user == qs[0]["질문"] else "DELETE FROM 병원"
        return {"sql": sql, "설명": "오답", "_usage": {"입력": 1, "캐시적중": 0, "출력": 1}}

    res = acc.evaluate(sample_db, sample_db, qs, llm=wrong)
    assert res[0]["정답여부"] is False and res[0]["거절이유"] is None
    assert res[1]["정답여부"] is False and res[1]["거절이유"]  # 검사가 DELETE를 막는다


def test_write_report(tmp_path):
    qs = _qs()
    res = [{"번호": "T1", "정답여부": True, "거절이유": None, "실행오류": None, "LLM_SQL": "x", "토큰": 15,
            "입력토큰": 10, "출력토큰": 5, "모델": "m1"},
           {"번호": "T2", "정답여부": False, "거절이유": "a|b", "실행오류": None, "LLM_SQL": "y", "토큰": 2,
            "입력토큰": 1, "출력토큰": 1, "모델": "m1"}]
    p = tmp_path / "r.md"
    acc.write_report(p, qs, res, "hospital_test", today="2026-01-01")
    text = p.read_text(encoding="utf-8")
    assert "문항 수: 2" in text and "1/2 = 50.0%" in text and "거절 수: 1" in text and "총 토큰: 17" in text
    assert "gemini-3.5-flash-lite" in text and "m1" in text and "질문 문장은 팀이 만든 시험 입력이다." in text


def test_main_requires_yes(monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("--yes 없이 호출됐다")
    monkeypatch.setattr(acc, "target_db_name", lambda: "hospital_test")
    monkeypatch.setattr(acc, "connect", boom)
    monkeypatch.setattr(acc, "connect_reader", boom)
    monkeypatch.setattr(acc, "evaluate", boom)
    with pytest.raises(SystemExit) as e:
        acc.main([])
    assert e.value.code == 2
    err = capsys.readouterr().err
    n = len(acc.load_questions())
    assert f"기본 {n}회" in err and f"최대 {2*n}회" in err and "--yes" in err
    assert "추정 입력" in err and "유료 표준 요금" in err
