"""장기요양 평가 수집을 가짜 세션으로 시험한다. 네트워크 호출은 없다."""
import json

import pytest
import requests

from 적재 import 장기요양_수집 as m

KEY = "test-key+/=가짜"


class FakeResp:
    def __init__(self, payload):
        self._p = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._p


class FakeSession:
    def __init__(self, total, fail_first=0):
        self.total, self.calls, self.fail = total, [], fail_first

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params)))
        if self.fail:
            self.fail -= 1
            raise requests.ConnectionError(f"boom {url}?serviceKey={params['serviceKey']}")
        start = (params["page"] - 1) * params["perPage"]
        rows = [{"연번": i} for i in range(start, min(start + params["perPage"], self.total))]
        return FakeResp({"currentCount": len(rows), "data": rows, "totalCount": self.total,
                         "page": params["page"], "perPage": params["perPage"]})


def test_fetch_pages_until_total():
    s = FakeSession(7)
    rows = m.fetch_edition(s, KEY, "20260625", per_page=3, sleep=lambda x: None)
    assert len(s.calls) == 3 and len(rows) == 7
    assert s.calls[0][0].startswith("https://api.odcloud.kr/api/15104801/v1/uddi:")
    assert s.calls[0][1]["serviceKey"] == KEY


def test_retries_three_times_then_masks_key():
    s = FakeSession(7, fail_first=3)
    with pytest.raises(RuntimeError) as e:
        m.fetch_edition(s, KEY, "20260625", per_page=3, sleep=lambda x: None)
    assert len(s.calls) == 3
    assert KEY not in str(e.value) and "***" in str(e.value)
    assert m.fetch_edition(FakeSession(2, fail_first=2), KEY, "20260625", sleep=lambda x: None)


def test_key_masked_in_error():
    s = FakeSession(5, fail_first=9)
    with pytest.raises(RuntimeError) as e:
        m.fetch_edition(s, KEY, "20260917", sleep=lambda x: None)
    assert KEY not in str(e.value)


def test_main_requires_yes():
    with pytest.raises(SystemExit) as e:
        m.main([])
    assert e.value.code == 2


def test_main_saves_without_key(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", KEY)
    monkeypatch.setattr(m, "_read_key", lambda: KEY)
    assert m.main(["--yes"], session=FakeSession(4), raw_dir=tmp_path, sleep=lambda x: None) == 0
    files = sorted(tmp_path.glob("장기요양평가_*.json"))
    assert len(files) == len(m.EDITIONS)
    for f in files:
        assert KEY not in f.read_text(encoding="utf-8")
        assert len(json.loads(f.read_text(encoding="utf-8"))) == 4
