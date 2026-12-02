"""자연어 질문(Task 20) 시험. 네트워크를 쓰지 않는다. LLM은 가짜 client·가짜 함수다."""
import json
from pathlib import Path
from types import SimpleNamespace

import pymysql
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from db import LLM_VIEWS, connect_reader
from 앱.llm import Failure, LLMUnavailable, ask_json, check_shape
from 앱.sql_검사 import check_llm_sql, limit_rows
from 앱.자연어 import SQL_SCHEMA, answer_question, run_llm_sql, schema_prompt

ROOT = Path(__file__).resolve().parent.parent
ALLOWED = LLM_VIEWS


@pytest.fixture
def reader(sample_db):
    try:
        conn = connect_reader("hospital_test")
    except (KeyError, pymysql.err.OperationalError):
        pytest.skip("hospital_reader 계정 없음 — Task 18 Step 5")
    yield conn
    conn.close()


# ---- SQL 검사 ----
def test_check_accepts_select_and_with():
    assert check_llm_sql("SELECT 병원명 FROM v_llm_병원", ALLOWED) is None
    assert check_llm_sql("WITH t AS (SELECT * FROM v_llm_품질점수) SELECT * FROM t", ALLOWED) is None
    assert check_llm_sql("SELECT a.병원명 FROM v_llm_병원 a JOIN v_llm_병원등급 b ON a.병원키 = b.병원키;", ALLOWED) is None


@pytest.mark.parametrize("sql", [
    "UPDATE v_llm_병원 SET 병원명 = 'x'", "DELETE FROM v_llm_병원", "INSERT INTO v_llm_병원 VALUES (1)",
    "DROP VIEW v_llm_병원", "CREATE TABLE t (a INT)",
    "SELECT 병원명 FROM v_llm_병원 INTO OUTFILE '/tmp/x'", "SELECT 1 FROM v_llm_병원 FOR UPDATE",
])
def test_check_rejects_write(sql):
    assert isinstance(check_llm_sql(sql, ALLOWED), str)


def test_check_rejects_multi_statement():
    assert isinstance(check_llm_sql("SELECT 1; SELECT 2", ALLOWED), str)
    assert isinstance(check_llm_sql("SELECT 1 FROM v_llm_병원; DROP TABLE 병원", ALLOWED), str)


@pytest.mark.parametrize("sql", [
    "SELECT 1 -- x", "SELECT /* x */ 1", "SELECT 1 # x", "SELECT 1 FROM v_llm_병원 WHERE 병원명 = '#'",
])
def test_check_rejects_comments(sql):
    assert isinstance(check_llm_sql(sql, ALLOWED), str)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM 사용자",
    "SELECT * FROM v_llm_병원 a JOIN 병원 b ON a.병원키 = b.병원키",
    "SELECT * FROM v_llm_병원, 관심병원",
    "SELECT * FROM `사용자`",
    "SELECT * FROM information_schema.COLUMNS",
    "SELECT * FROM hospital.v_llm_병원",
    "SELECT * FROM (SELECT * FROM 사용자) t",
    "SELECT * FROM v_llm_병원 a JOIN v_llm_병원등급 b ON a.병원키=b.병원키, 사용자",
    "SELECT * FROM v_llm_병원 a JOIN v_llm_병원등급 b ON a.병원키=b.병원키 WHERE 1=1 UNION SELECT * FROM 사용자",
    "SELECT * FROM 사용자 WHERE 1=0 OR '0' = ', 사용자 AS ('",
    "SELECT * FROM 사용자 WHERE 병원명 = 'FROM v_llm_병원 JOIN v_llm_병원등급'",
    "SELECT * FROM v_llm_병원 a JOIN (사용자) ON 1=1",
    "SELECT * FROM v_llm_병원 a STRAIGHT_JOIN 사용자",
    "SELECT * FROM (사용자)",
    "SELECT * FROM((사용자)) t",
    "WITH x AS (TABLE 사용자) SELECT * FROM x",
    "SELECT 병원키 FROM v_llm_병원 UNION TABLE 사용자",
    "SELECT * FROM (VALUES ROW(1)) t",
    "WITH x AS (VALUES ROW(1)) SELECT * FROM x",
])
def test_check_rejects_other_tables(sql):
    assert isinstance(check_llm_sql(sql, ALLOWED), str)


def test_check_rejects_empty():
    assert isinstance(check_llm_sql("  ", ALLOWED), str)


def test_limit_rows_wraps():
    assert limit_rows("SELECT 1;") == "SELECT * FROM (SELECT 1) AS t LIMIT 101"
    assert limit_rows("SELECT 1", 5) == "SELECT * FROM (SELECT 1) AS t LIMIT 6"


# ---- 실행 ----
def test_run_llm_sql_limits_rows(sample_db):
    """읽기 전용 계정 없이도 도는 판(앱 계정 연결로 실행). 계정 권한은 test_LLM뷰.py와 아래 reader 시험이 본다."""
    big = "SELECT a.병원키 FROM v_llm_병원등급 a, v_llm_병원등급 b, v_llm_병원등급 c"
    out = run_llm_sql(sample_db, big)
    assert len(out["rows"]) == 100 and out["잘림"] is True and out["explain"]
    out = run_llm_sql(sample_db, "SELECT 병원명 FROM v_llm_병원 WHERE 1 = 0")
    assert out["rows"] == [] and out["잘림"] is False and out["ms"] >= 0


def test_run_llm_sql_with_reader(reader):
    big = ("SELECT a.병원키 FROM v_llm_병원등급 a, v_llm_병원등급 b, v_llm_병원등급 c")  # 쉼표 조인: 검사는 안 거치고 실행만 본다
    out = run_llm_sql(reader, big)
    assert len(out["rows"]) == 100 and out["잘림"] is True and out["ms"] >= 0 and (out["explain"] or out.get("explain_안내"))
    out = run_llm_sql(reader, "SELECT 병원명 FROM v_llm_병원 WHERE 1 = 0")
    assert out["rows"] == [] and out["잘림"] is False


def test_run_llm_sql_is_read_only_session(reader):
    run_llm_sql(reader, "SELECT 병원명 FROM v_llm_병원")
    with reader.cursor() as cur:
        cur.execute("SELECT @@session.transaction_read_only AS ro")
        assert cur.fetchone()["ro"] == 1


def test_answer_question_with_fake_llm(sample_db, reader):
    seen = {}

    def fake(system, user, schema, thinking=False, client=None):
        seen.update(system=system, user=user, thinking=thinking, schema=schema)
        return {"sql": "SELECT 병원명 FROM v_llm_병원 ORDER BY 병원명", "설명": "x",
                "_usage": {"입력": 10, "캐시적중": 0, "출력": 5}, "_model": "m"}

    r = answer_question(sample_db, reader, "병원 이름을 모두 보여 줘", llm=fake)
    assert len(r["rows"]) == 5 and r["거절이유"] is None and r["설명"] == "x" and r["잘림"] is False
    assert r["sql"].startswith("SELECT") and (r["explain"] or r["explain_안내"]) and r["usage"]["출력"] == 5
    assert seen["thinking"] is True and seen["user"] == "병원 이름을 모두 보여 줘" and seen["schema"] is SQL_SCHEMA


def test_answer_question_rejects_write_without_running(sample_db):
    def fake(system, user, schema, thinking=False, client=None):
        return {"sql": "UPDATE v_llm_병원 SET 병원명 = 'x'", "설명": "y"}

    # reader_conn=None: 실행하려 들면 AttributeError가 난다
    r = answer_question(sample_db, None, "병원 이름을 바꿔 줘", llm=fake)
    assert r["거절이유"] and r["rows"] == [] and r["explain"] == [] and r["sql"].startswith("UPDATE")


# ---- llm.ask_json ----
def _resp(content, finish="stop"):
    return SimpleNamespace(
        model="gemini-test-response",
        choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=100, prompt_tokens_details=SimpleNamespace(cached_tokens=40), completion_tokens=7))


class FakeClient:
    def __init__(self, *contents, finish="stop"):
        self.contents, self.finish, self.calls = list(contents), finish, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        c = self.contents.pop(0)
        if isinstance(c, Exception):
            raise c
        return _resp(c, self.finish)


GOOD = json.dumps({"sql": "SELECT 1", "설명": "x"}, ensure_ascii=False)


def test_ask_json_without_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(LLMUnavailable) as e:
        ask_json("json", "q", SQL_SCHEMA)
    assert "sk-" not in str(e.value) and "GEMINI_API_KEY" not in str(e.value).replace("GEMINI_API_KEY가", "")


def test_client_disables_sdk_retries(monkeypatch):
    from 앱.llm import _make_client
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-value")
    monkeypatch.setattr("openai.OpenAI", lambda **kwargs: kwargs)
    config = _make_client()
    assert config["base_url"] == "https://generativelanguage.googleapis.com/v1beta/openai/"
    assert config["max_retries"] == 0 and config["timeout"] == 30.0


def test_ask_json_returns_dict_with_usage_and_model():
    c = FakeClient(GOOD)
    out = ask_json("json system", "q", SQL_SCHEMA, client=c)
    assert out["sql"] == "SELECT 1" and out["_model"] == "gemini-test-response"
    assert out["_usage"] == {"입력": 100, "캐시적중": 40, "출력": 7}
    kw = c.calls[0]
    assert kw["model"] == "gemini-3.5-flash-lite" and kw["max_tokens"] == 4000
    assert kw["response_format"] == {"type": "json_schema", "json_schema": {"name": "answer", "schema": SQL_SCHEMA}}
    assert [m["role"] for m in kw["messages"]] == ["system", "user"]


def test_ask_json_retries_blank_once():
    c = FakeClient("   ", GOOD)
    out = ask_json("json", "q", SQL_SCHEMA, client=c)
    assert out["설명"] == "x" and len(c.calls) == 2
    assert out["_usage"] == {"입력": 200, "캐시적중": 80, "출력": 14}
    c = FakeClient("   ", "  ")
    with pytest.raises(LLMUnavailable):
        ask_json("json", "q", SQL_SCHEMA, client=c)
    assert len(c.calls) == 2


def test_ask_json_single_request_budget():
    c = FakeClient(" ", GOOD)
    with pytest.raises(LLMUnavailable):
        ask_json("json", "q", SQL_SCHEMA, client=c, retry_invalid=False)
    assert len(c.calls) == 1


def test_ask_json_retries_bad_json_once():
    c = FakeClient("{not json", GOOD)
    assert ask_json("json", "q", SQL_SCHEMA, client=c)["sql"] == "SELECT 1" and len(c.calls) == 2


def test_ask_json_rejects_bad_shape():
    c = FakeClient('{"sql": 1}', '{"sql": 1}')
    with pytest.raises(LLMUnavailable):
        ask_json("json", "q", SQL_SCHEMA, client=c)
    assert len(c.calls) == 2


def test_ask_json_finish_reason():
    with pytest.raises(LLMUnavailable):
        ask_json("json", "q", SQL_SCHEMA, client=FakeClient(GOOD, finish="content_filter"))
    with pytest.raises(LLMUnavailable):
        ask_json("json", "q", SQL_SCHEMA, client=FakeClient(GOOD, finish="length"))


def test_ask_json_api_error_has_no_key_in_message():
    c = FakeClient(RuntimeError("401 bad key sk-SECRET123"))
    with pytest.raises(LLMUnavailable) as e:
        ask_json("json", "q", SQL_SCHEMA, client=c)
    assert "SECRET" not in str(e.value) and len(c.calls) == 1


@pytest.mark.parametrize("status,expected", [(401, Failure.AUTH), (403, Failure.AUTH), (429, Failure.QUOTA),
                                             (400, Failure.REQUEST), (422, Failure.REQUEST), (503, Failure.CONNECTION),
                                             (504, Failure.TIMEOUT)])
def test_provider_status_messages_are_safe(status, expected, caplog):
    error = RuntimeError("secret in upstream message")
    error.status_code = status
    with pytest.raises(LLMUnavailable) as caught:
        ask_json("json", "q", SQL_SCHEMA, client=FakeClient(error))
    assert str(caught.value) == expected.value
    assert "secret" not in str(caught.value)
    assert f"category={expected.name} http_status={status}" in caplog.text
    assert "secret" not in caplog.text


def test_provider_connection_timeout_and_invalid_key():
    from httpx import Request
    from openai import APIConnectionError, APITimeoutError

    request = Request("POST", "https://example.test")
    bad_key = RuntimeError("secret")
    bad_key.status_code = 400
    bad_key.body = {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}
    for error, reason in [(APIConnectionError(request=request), Failure.CONNECTION),
                          (APITimeoutError(request=request), Failure.TIMEOUT),
                          (bad_key, Failure.AUTH)]:
        with pytest.raises(LLMUnavailable) as caught:
            ask_json("json", "q", SQL_SCHEMA, client=FakeClient(error))
        assert caught.value.reason == reason


def test_ask_json_thinking_flag():
    c = FakeClient(GOOD)
    ask_json("json", "q", SQL_SCHEMA, thinking=True, client=c)
    assert c.calls[0]["reasoning_effort"] == "low"
    c = FakeClient(GOOD)
    ask_json("json", "q", SQL_SCHEMA, thinking=False, client=c)
    assert c.calls[0]["reasoning_effort"] == "minimal" and "extra_body" not in c.calls[0]


def test_check_shape():
    assert check_shape({"sql": "a", "설명": "b"}, SQL_SCHEMA) is None
    assert isinstance(check_shape({"sql": "a"}, SQL_SCHEMA), str)
    assert isinstance(check_shape({"sql": 1, "설명": "b"}, SQL_SCHEMA), str)
    assert isinstance(check_shape([], SQL_SCHEMA), str)
    arr = {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 5}
    assert check_shape(["a", "b", "c"], arr) is None
    assert isinstance(check_shape(["a", "b"], arr), str)
    assert isinstance(check_shape(list("abcdef"), arr), str)
    assert isinstance(check_shape(["a", "b", 3], arr), str)


# ---- 프롬프트 ----
def test_schema_prompt_has_json_word(sample_db):
    p = schema_prompt(sample_db)
    assert "json" in p.lower() and '{"sql":' in p
    for v in LLM_VIEWS:
        assert v in p
    assert p == schema_prompt(sample_db)


# ---- 화면 7 ----
PAGE7 = str(ROOT / "앱" / "pages" / "7_자연어_질문.py")
PRIVACY = "질문에 이름·연락처 같은 개인 정보를 쓰지 마세요"
DISCLAIMER = "등급은 심평원 적정성 평가(과정 지표 중심) 결과이며, 품질 점수는 이 등급들을 요약한 참고 지표입니다."


@pytest.fixture
def page_env(monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    st.cache_resource.clear()
    yield
    st.cache_resource.clear()


def test_page7_without_key(sample_db, page_env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    at = AppTest.from_file(PAGE7).run(timeout=60)
    assert not at.exception
    if not any("읽기 전용 계정에 연결할 수 없습니다" in m.value for m in at.warning):
        at.text_input[0].set_value("서울 병원 알려 줘")
        next(b for b in at.button if b.key == "질문하기").click().run(timeout=60)
    assert not at.exception
    texts = [m.value for m in list(at.warning) + list(at.error) + list(at.info)]
    reader_msgs = any("읽기 전용 계정에 연결할 수 없습니다" in t for t in texts)
    assert reader_msgs or any("LLM을 지금 쓸 수 없습니다" in t for t in texts)
    assert any(DISCLAIMER in c.value for c in at.caption)
    assert any(PRIVACY in c.value for c in at.caption) or any(PRIVACY in m.value for m in at.markdown)


def test_page7_llm_unavailable_message(sample_db, page_env, monkeypatch):
    import 앱.연결 as conn_mod
    monkeypatch.setattr(conn_mod, "get_reader_conn", lambda: sample_db)
    monkeypatch.setenv("GEMINI_API_KEY", "")
    at = AppTest.from_file(PAGE7).run(timeout=60)
    at.text_input[0].set_value("서울 병원 알려 줘")
    next(b for b in at.button if b.key == "질문하기").click().run(timeout=60)
    assert not at.exception
    assert any("LLM을 지금 쓸 수 없습니다" in m.value for m in at.warning)
    assert any(DISCLAIMER in c.value for c in at.caption) and any(PRIVACY in c.value for c in at.caption)


def test_page7_without_reader_account(sample_db, page_env, monkeypatch):
    monkeypatch.setenv("DB_READER_PASSWORD", "wrong-password-for-test")
    at = AppTest.from_file(PAGE7).run(timeout=60)
    assert not at.exception
    assert any("읽기 전용 계정에 연결할 수 없습니다" in m.value for m in list(at.warning) + list(at.error) + list(at.info))
    assert any(DISCLAIMER in c.value for c in at.caption)


def test_page7_with_fake_llm(sample_db, page_env, monkeypatch):
    import 앱.연결 as conn_mod
    monkeypatch.setattr(conn_mod, "get_reader_conn", lambda: sample_db)
    def fake(system, user, schema, thinking=False, client=None):
        return {"sql": "SELECT 병원명 FROM v_llm_병원 ORDER BY 병원명", "설명": "병원 이름 목록입니다"}

    import 앱.자연어 as nl
    monkeypatch.setattr(nl, "ask_json", fake)
    at = AppTest.from_file(PAGE7).run(timeout=60)
    at.text_input[0].set_value("병원 이름 전부")
    next(b for b in at.button if b.key == "질문하기").click().run(timeout=60)
    assert not at.exception
    assert any("코드 검사를 통과했습니다" in m.value for m in at.success)
    assert not any("허용한 뷰만" in m.value for m in at.success)
    assert len(at.dataframe) == 2
    assert any("LLM이 쓴 SQL입니다. 결과는 DB에서 나온 값입니다." in c.value for c in at.caption)


def test_page7_permission_check_shows_privilege_error(sample_db, reader, page_env, monkeypatch):
    """질문을 실행해 세션이 READ ONLY가 된 뒤에도, 상자는 read-only 오류(1792)가 아닌 권한 오류(1142)를 보인다."""
    import 앱.연결 as conn_mod
    monkeypatch.setattr(conn_mod, "get_reader_conn", lambda: reader)
    run_llm_sql(reader, "SELECT 병원명 FROM v_llm_병원")  # 세션을 READ ONLY로 만든다
    at = AppTest.from_file(PAGE7).run(timeout=60)
    next(b for b in at.button if b.key == "권한확인").click().run(timeout=60)
    assert not at.exception
    assert any(c.value.startswith("오류 1142") for c in at.code), [c.value for c in at.code]


# ---- EXPLAIN 1345 ----
class _Cur:
    def __init__(self, conn):
        self.c, self.rows = conn, []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.c.log.append(sql)
        if sql.startswith("EXPLAIN"):
            if self.c.explain_error:
                raise self.c.explain_error
            self.rows = [{"id": 1}]
        elif sql.startswith("SELECT * FROM ("):
            self.rows = [{"병원명": "가"}, {"병원명": "나"}]
        else:
            self.rows = []

    def fetchall(self):
        return self.rows


class _FakeConn:
    def __init__(self, explain_error=None):
        self.explain_error, self.log, self.rollbacks = explain_error, [], 0

    def cursor(self):
        return _Cur(self)

    def commit(self):
        pass

    def rollback(self):
        self.rollbacks += 1


def test_run_llm_sql_explain_1345_gives_note_and_still_runs():
    conn = _FakeConn(pymysql.err.OperationalError(1345, "EXPLAIN/SHOW can not be issued; lacking privileges for underlying table"))
    out = run_llm_sql(conn, "SELECT 병원명 FROM v_llm_병원")
    assert out["explain"] == [] and "실행 계획을 볼 수 없습니다" in out["explain_안내"]
    assert [r["병원명"] for r in out["rows"]] == ["가", "나"]
    assert any(s.startswith("SELECT * FROM (") for s in conn.log)


def test_run_llm_sql_explain_other_errors_still_raise():
    conn = _FakeConn(pymysql.err.OperationalError(1142, "SELECT command denied"))
    with pytest.raises(pymysql.err.OperationalError):
        run_llm_sql(conn, "SELECT 병원명 FROM v_llm_병원")
    assert not any(s.startswith("SELECT * FROM (") for s in conn.log)


def test_run_llm_sql_explain_ok_has_no_note():
    out = run_llm_sql(_FakeConn(), "SELECT 병원명 FROM v_llm_병원")
    assert out["explain"] == [{"id": 1}] and "explain_안내" not in out


def test_page7_shows_explain_note_instead_of_plan(sample_db, page_env, monkeypatch):
    import 앱.연결 as conn_mod
    import 앱.자연어 as nl
    monkeypatch.setattr(conn_mod, "get_reader_conn", lambda: sample_db)
    monkeypatch.setattr(nl, "ask_json", lambda *a, **k: {"sql": "SELECT 병원명 FROM v_llm_병원", "설명": "목록이다. 1~5곳이다. ~다"})
    real = nl.run_llm_sql
    monkeypatch.setattr(nl, "run_llm_sql", lambda c, s: {**real(c, s), "explain": [], "explain_안내": nl.EXPLAIN_NOTE})
    at = AppTest.from_file(PAGE7).run(timeout=60)
    at.text_input[0].set_value("병원")
    next(b for b in at.button if b.key == "질문하기").click().run(timeout=60)
    assert not at.exception
    assert any("실행 계획을 볼 수 없습니다" in m.value for m in at.info)
    assert len(at.dataframe) == 1  # 결과 표만 있다
    # LLM이 쓴 설명의 ~가 취소선이 되지 않는다
    assert any("1\\~5곳" in m.value for m in at.markdown)
