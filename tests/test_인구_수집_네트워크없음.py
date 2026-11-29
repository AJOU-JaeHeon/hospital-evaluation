"""fetch_population을 가짜 세션으로 시험한다. 네트워크 호출은 없다."""
import json
import pytest
import requests
from 적재 import 인구_수집 as m

KEY = "test-key+/=가짜"


def _item(adm, sido, sgg, ym="202609"):
    return {"admmCd": adm, "ctpvNm": sido, "sggNm": sgg, "totNmprCnt": "100", "hhCnt": "50", "statsYm": ym}


class FakeResp:
    def __init__(self, payload):
        self._p = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._p


def _payload(items, code="00", total=None):
    body = {"items": {"item": items} if items is not None else "", "totalCount": total if total is not None else
            (len(items) if isinstance(items, list) else 1)}
    return {"response": {"header": {"resultCode": code, "resultMsg": "x"}, "body": body}}


class FakeSession:
    """handler(params) -> payload. 받은 params를 calls에 쌓는다."""
    def __init__(self, handler):
        self.handler, self.calls = handler, []

    def get(self, url, params=None, timeout=None):
        self.calls.append(dict(params))
        return FakeResp(self.handler(params))


def _run(handler, tmp_path, monkeypatch, sidos=("11", "26")):
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", KEY)
    monkeypatch.setattr(m, "SIDO_PREFIXES", list(sidos))
    sess = FakeSession(handler)
    out = m.fetch_population("202609", session=sess, out_dir=tmp_path, sleep=lambda s: None)
    return sess, out


def _handler(params):
    if params["lv"] == 1:
        return _payload([_item("1100000000", "서울특별시", ""), _item("2600000000", "부산광역시", "")])
    if params["admmCd"].startswith("11"):
        return _payload([_item("1111000000", "서울특별시", "종로구"), _item("1114000000", "서울특별시", "중구")])
    return _payload(_item("2611000000", "부산광역시", "중구"))  # 1건은 dict


def test_list_and_dict_items_and_key_not_saved(tmp_path, monkeypatch):
    sess, (sgg, sido) = _run(_handler, tmp_path, monkeypatch)
    assert len(sgg) == 3 and len(sido) == 2
    assert all(c["serviceKey"] == KEY for c in sess.calls)  # 디코딩 키를 params로 넘긴다
    for f in tmp_path.glob("*.json"):
        assert KEY not in f.read_text(encoding="utf-8")
    assert json.loads((tmp_path / "인구_202609.json").read_text(encoding="utf-8"))


def test_non_normal_code_skips_and_records(tmp_path, monkeypatch):
    def h(params):
        if params["lv"] == 2 and params["admmCd"].startswith("26"):
            return _payload(None, code="03", total=0)  # NODATA
        return _handler(params)
    _, (sgg, _) = _run(h, tmp_path, monkeypatch)
    assert len(sgg) == 2
    assert any("26" in s for s in m.SKIPPED)


def test_stats_ym_mismatch_raises(tmp_path, monkeypatch):
    def h(params):
        if params["lv"] == 2:
            return _payload([_item("1111000000", "서울특별시", "종로구", ym="202608")])
        return _handler(params)
    with pytest.raises(RuntimeError, match="statsYm"):
        _run(h, tmp_path, monkeypatch)


def test_request_exception_masks_key(tmp_path, monkeypatch):
    def h(params):
        raise requests.ConnectionError(f"fail url ?serviceKey={params['serviceKey']}")
    with pytest.raises(RuntimeError) as ei:
        _run(h, tmp_path, monkeypatch)
    assert "***" in str(ei.value) and KEY not in str(ei.value)


def test_missing_key_message(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_GO_KR_SERVICE_KEY", raising=False)
    monkeypatch.setattr(m, "load_dotenv", lambda *a, **k: None)
    with pytest.raises(RuntimeError, match="DATA_GO_KR_SERVICE_KEY가 .env에 없다"):
        m.fetch_population("202609", session=FakeSession(_handler), out_dir=tmp_path, sleep=lambda s: None)


def _real_payload(items, code="0"):
    """2026-11-29 실제 응답 형태: Response > head, items (body 없음)."""
    return {"Response": {"head": {"resultCode": code, "resultMsg": "NORMAL_SERVICE", "pageNo": "1",
                                  "numOfRows": "100", "totalCount": str(len(items))},
                         "items": {"item": items}}}


def test_real_response_shape(tmp_path, monkeypatch):
    def handler(params):
        if params["lv"] == 1:
            return _real_payload([_item("1100000000", "서울특별시", ""), _item("2600000000", "부산광역시", "")])
        if params["admmCd"].startswith("11"):
            return _real_payload([_item("1111000000", "서울특별시", "종로구")])
        return _real_payload([_item("2611000000", "부산광역시", "중구")])
    sess, (sgg, sido) = _run(handler, tmp_path, monkeypatch)
    assert len(sido) == 2 and list(sgg["sggNm"]) == ["종로구", "중구"]
    assert m.SKIPPED == []
