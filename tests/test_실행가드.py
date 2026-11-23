"""지우거나 다시 쓰는 스크립트의 가드. --yes 없이는 멈추고, 다른 DB는 지우지 않는다. hospital_test만 쓴다."""
import pytest

import 분석.규모분석 as 규모분석
import 분석.품질점수 as 품질점수
import 적재.적재_실행 as 적재_실행
from db import query


def _tables(conn):
    return {r["t"] for r in query(conn, "SELECT table_name AS t FROM information_schema.tables "
                                        "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'")}


@pytest.mark.parametrize("module, words", [
    (적재_실행, ["모든 테이블을 지우고", "시연 사용자"]),
    (품질점수, ["지우고 다시 넣는다", "분석.규모분석을 다시"]),
    (규모분석, ["UPDATE한다"]),
])
def test_main_refuses_without_yes(module, words, monkeypatch, capsys):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    monkeypatch.setattr(module, "connect", lambda *a, **k: pytest.fail("--yes 없이 DB에 연결했다"))
    with pytest.raises(SystemExit) as e:
        module.main([])
    assert e.value.code == 2
    err = capsys.readouterr().err
    assert "`hospital_test`" in err and "--yes" in err
    for w in words:
        assert w in err


def test_reset_schema_refuses_other_database(schema_db):
    before = _tables(schema_db)
    with pytest.raises(RuntimeError, match="아무것도 지우지 않았다"):
        적재_실행.reset_schema(schema_db, "hospital")
    assert _tables(schema_db) == before and len(before) == 23


def test_reset_schema_runs_on_expected_database(schema_db):
    적재_실행.reset_schema(schema_db, "hospital_test")
    assert len(_tables(schema_db)) == 23
