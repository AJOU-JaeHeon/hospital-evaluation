"""건보공단 장기요양기관 평가 결과(공공데이터포털 15104801, 수시평가 15168158)를 odcloud API로 받는다.

서비스 키는 .env의 DATA_GO_KR_SERVICE_KEY에서만 읽는다(인구_수집._read_key). 출력·로그·오류·저장 파일에 남기지 않는다.
판마다 원본 JSON을 결과/원본/장기요양평가_<판>.json으로 저장한다(행 목록, 키 없음).
"""
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import require_yes  # noqa: E402
from 적재.인구_수집 import _read_key, mask_key  # noqa: E402

BASE_URL = "https://api.odcloud.kr/api"
RAW_DIR = ROOT / "결과" / "원본"

# 판 → (평가구분 종류, 경로). 출처: 설계 5.1 ②③과 constraints-ltc(2026-11-30 확인).
EDITIONS: dict[str, tuple[str, str]] = {
    "20230926": ("정기", "/15104801/v1/uddi:feaa4f79-d3a1-4338-ac79-818efec2d2e7"),
    "20231231": ("정기", "/15104801/v1/uddi:3af0525a-9c44-42e3-bd57-8149e85b2c1e"),
    "20241231": ("정기", "/15104801/v1/uddi:dc1d3762-565e-4abb-bda1-956231068bc8"),
    "20260625": ("정기", "/15104801/v1/uddi:894abcb2-822d-4e53-87a3-9d805e5c915d"),
    "20260917": ("수시", "/15168158/v1/uddi:89bfff70-1dc9-4435-b85a-92ab73dd1e62"),
}


def raw_path(판: str, raw_dir: Path = RAW_DIR) -> Path:
    return Path(raw_dir) / f"장기요양평가_{판}.json"


def _get_page(session, key: str, url: str, page: int, per_page: int, sleep) -> dict:
    """한 쪽을 부른다. 실패하면 세 번까지 다시 부르고, 그래도 안 되면 키를 가린 RuntimeError."""
    last = ""
    for attempt in range(3):
        try:
            resp = session.get(url, params={"page": page, "perPage": per_page, "serviceKey": key},
                               timeout=120)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, dict) or "data" not in data:
                # odcloud 오류 응답: {"code": -4, "msg": "..."} 꼴
                raise ValueError(f"예상한 응답이 아니다: {str(data)[:200]}")
            return data
        except (requests.RequestException, ValueError) as e:
            last = mask_key(f"{type(e).__name__}: {e}", key)
            if attempt < 2:
                sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"쪽 {page} 호출 실패(세 번 시도): {last}") from None


def fetch_edition(session, key: str, 판: str, per_page: int = 5000, sleep=time.sleep) -> list[dict]:
    """한 판의 모든 행. 쪽을 totalCount까지 넘기고, 받은 행 수가 totalCount와 다르면 RuntimeError."""
    url = BASE_URL + EDITIONS[판][1]
    rows: list[dict] = []
    page, total = 1, None
    while True:
        data = _get_page(session, key, url, page, per_page, sleep)
        total = int(data.get("totalCount") or 0)
        got = data.get("data") or []
        rows += got
        if not got or len(rows) >= total:
            break
        page += 1
    if len(rows) != total:
        raise RuntimeError(f"판 {판}: 받은 행 {len(rows)}개가 totalCount {total}와 다르다")
    return rows


class _CountingSession:
    """session.get 호출 수를 센다."""
    def __init__(self, inner):
        self.inner, self.calls = inner, 0

    def get(self, *a, **kw):
        self.calls += 1
        return self.inner.get(*a, **kw)


def main(argv=None, session=None, raw_dir: Path | None = None, sleep=time.sleep) -> int:
    require_yes(argv, "경고: 건보공단 장기요양 평가 API를 판 5개, 약 20번 부르고 "
                      "결과/원본/장기요양평가_<판>.json을 다시 쓴다. 네트워크 호출이라 사용자 승인 뒤에만 한다.")
    key = _read_key()
    sess = _CountingSession(session or requests.Session())
    out = Path(raw_dir) if raw_dir else RAW_DIR
    out.mkdir(parents=True, exist_ok=True)
    total_calls = 0
    for 판 in EDITIONS:
        before = sess.calls
        try:
            rows = fetch_edition(sess, key, 판, sleep=sleep)
        except RuntimeError as e:
            print(f"판 {판} 실패: {mask_key(str(e), key)}", file=sys.stderr)
            return 1
        # 행마다 한 줄. 키가 들어 있으면 저장하지 않는다.
        text = "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n"
        if key in text:
            print(f"판 {판}: 저장할 내용에 키가 들어 있어 저장하지 않았다", file=sys.stderr)
            return 1
        raw_path(판, out).write_text(text, encoding="utf-8")
        calls = sess.calls - before
        total_calls += calls
        print(f"판 {판}: {len(rows):,}행, 호출 {calls}번, 저장 {raw_path(판, out).name}", flush=True)
    print(f"호출 합계 {total_calls}번")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
