"""행정안전부 주민등록 인구(공공데이터포털 15108065)를 받아 시군구 표와 맞춘다.

서비스 키는 .env의 DATA_GO_KR_SERVICE_KEY에서만 읽는다. 출력·로그·오류·저장 파일에 남기지 않는다.
"""
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote, quote_plus

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, execute, insert_many, query  # noqa: E402
from 적재.정제 import (SIDO_SHORT, drop_parent_cities, hira_sggu_key,  # noqa: E402
                       mois_sggu_key, mois_sido_code)

STATS_YM = "202609"
URL = "https://apis.data.go.kr/1741000/admmPpltnHhStus/selectAdmmPpltnHhStus"
RAW_DIR = ROOT / "결과" / "원본"
COLUMNS = ["admmCd", "ctpvNm", "sggNm", "totNmprCnt", "hhCnt", "statsYm"]

# 정상 결과 코드. 2026-11-29 첫 실제 호출에서 "0"(NORMAL_SERVICE)을 확인했다. "00"은 문서상 값.
NORMAL_CODES = {"0", "00"}
# 시도 코드 앞 두 자리. lv=1 한 번으로 시도가 다 오지 않을 때만 쓴다(2026-10 확인용 표본 기준).
# 광주·전남이 나뉜 달이면 29, 46도 시도해야 한다.
SIDO_PREFIXES = ["11", "12", "26", "27", "28", "30", "31", "36", "41", "43", "44", "47", "48",
                 "50", "51", "52"]
# 마지막 fetch_population에서 정상 응답이 아니어서 건너뛴 시도 코드(설명 포함).
SKIPPED: list[str] = []


def mask_key(text: str, key: str) -> str:
    """원문·quote·quote_plus 형태의 키를 ***로 바꾼다."""
    if not key:
        return text
    for form in (key, quote(key, safe=""), quote_plus(key)):
        text = text.replace(form, "***")
    return text


def _read_key() -> str:
    load_dotenv(ROOT / ".env", override=False)
    key = os.environ.get("DATA_GO_KR_SERVICE_KEY")
    if not key:
        raise RuntimeError("DATA_GO_KR_SERVICE_KEY가 .env에 없다")
    return key


def _call(session, key: str, **extra) -> tuple[str, list[dict], int]:
    """한 번 호출해 (결과코드, 행 목록, totalCount)를 돌려준다. 네트워크는 session.get 한 곳뿐."""
    params = {"serviceKey": key, "type": "JSON", "numOfRows": 100, "regSeCd": 1} | extra
    for attempt in range(3):  # 2026-11-29 첫 실행에서 읽기 시간 초과가 한 번 났다. 세 번까지 다시 부른다.
        try:
            resp = session.get(URL, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            break
        except requests.RequestException as e:
            if attempt == 2:
                raise RuntimeError(mask_key(str(e), key)) from None
    if "Response" in data:  # 2026-11-29 실제 응답: Response > head(resultCode, totalCount), items
        r = data["Response"]
        head = r.get("head") or {}
        code = str(head.get("resultCode", ""))
        body = {"items": r.get("items"), "totalCount": head.get("totalCount")}
    else:  # 문서상 형태: response > header, body
        r = data.get("response", {})
        code = str(r.get("header", {}).get("resultCode", ""))
        body = r.get("body") or {}
    items = body.get("items")
    item = items.get("item") if isinstance(items, dict) else None
    if item is None:
        rows = []
    elif isinstance(item, dict):  # 1건이면 list가 아니라 dict로 온다
        rows = [item]
    else:
        rows = list(item)
    return code, rows, int(body.get("totalCount") or 0)


def _fetch_all(session, key, sleep, **extra) -> tuple[str, list[dict]]:
    """pageNo를 totalCount까지 돌린다. 정상이 아니면 (코드, [])."""
    rows, page = [], 1
    while True:
        code, got, total = _call(session, key, pageNo=page, **extra)
        sleep(0.3)
        if code not in NORMAL_CODES:
            return code, []
        rows += got
        if not got or len(rows) >= total:
            return code, rows
        page += 1


def _frame(rows: list[dict], stats_ym: str) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS)
    bad = df[df["statsYm"].astype(str) != stats_ym]
    if len(bad):
        raise RuntimeError(f"statsYm이 요청 연월 {stats_ym}과 다른 행이 {len(bad)}개 있다")
    return df


def fetch_population(stats_ym: str = STATS_YM, session=None, out_dir=None,
                     sleep=time.sleep) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(시군구 행, 시도 합계 행)을 받아 원본 JSON으로 저장한다. session·out_dir·sleep은 시험용 이음매다."""
    key = _read_key()
    session = session or requests.Session()
    out_dir = Path(out_dir) if out_dir else RAW_DIR
    SKIPPED.clear()

    # ① 시도 행(lv=1). 한 번에 다 오는지는 첫 실제 호출에서 확인한다(가정: 1100000000으로 시작).
    code, sido_rows = _fetch_all(session, key, sleep, lv=1, admmCd="1100000000",
                                 srchFrYm=stats_ym, srchToYm=stats_ym)
    if code in NORMAL_CODES and len({r["admmCd"] for r in sido_rows}) >= 16:
        print("시도 목록: lv=1 한 번으로 받음")
    else:
        print(f"시도 목록: lv=1 한 번으로 안 와서 시도 코드마다 받음(첫 결과코드 {code})")
        sido_rows = []
        for p in SIDO_PREFIXES:
            c, r = _fetch_all(session, key, sleep, lv=1, admmCd=p + "00000000",
                              srchFrYm=stats_ym, srchToYm=stats_ym)
            if c not in NORMAL_CODES:
                SKIPPED.append(f"{p}00000000 시도(lv=1) 결과코드 {c}")
            sido_rows += r
    sido_rows = list({r["admmCd"]: r for r in sido_rows}.values())  # 코드 중복 제거
    sido = _frame(sido_rows, stats_ym)

    # ② 시도마다 시군구(lv=2)
    sgg_rows = []
    for adm in sido["admmCd"]:
        c, r = _fetch_all(session, key, sleep, lv=2, admmCd=adm, srchFrYm=stats_ym, srchToYm=stats_ym)
        if c not in NORMAL_CODES:
            SKIPPED.append(f"{adm} 시군구(lv=2) 결과코드 {c}")
            continue
        sgg_rows += r
    sgg = _frame(sgg_rows, stats_ym)

    # ⑤ 저장. 키가 들어가면 안 된다.
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in (("인구", sgg), ("인구시도", sido)):
        text = json.dumps(df.to_dict("records"), ensure_ascii=False, indent=1)
        assert key not in text, "저장할 내용에 키가 들어 있다"
        (out_dir / f"{name}_{stats_ym}.json").write_text(text, encoding="utf-8")
    return sgg, sido


def match_population(sggu: list[dict], mois: pd.DataFrame):
    """행안부 행을 (시도코드, 정규화 이름)으로 시군구와 맞춘다."""
    index = {}
    for r in mois.to_dict("records"):
        k = (mois_sido_code(r["ctpvNm"], r["sggNm"]), mois_sggu_key(r["sggNm"]))
        index.setdefault(k, []).append(r)
    pop, codes, unmatched = [], [], []
    for s in sggu:
        k = (s["시도코드"], hira_sggu_key(SIDO_SHORT[s["시도코드"]], s["시군구명"]))
        hits = index.get(k, [])
        if len(hits) != 1:  # 0건: 대응 없음, 2건 이상: 모호해서 짐작하지 않는다
            unmatched.append(f'{s["시군구코드"]} {s["시도코드"]} {s["시군구명"]} (대응 {len(hits)}건)')
            continue
        r = hits[0]
        pop.append((s["시군구코드"], str(r["statsYm"]), int(str(r["totNmprCnt"]).replace(",", "")),
                    int(str(r["hhCnt"]).replace(",", ""))))
        codes.append((r["admmCd"], s["시군구코드"]))
    return pop, codes, unmatched


def main() -> None:
    sgg, sido = fetch_population()
    kept = drop_parent_cities(sgg)
    conn = connect()
    sggu = query(conn, "SELECT 시군구코드, 시도코드, 시군구명 FROM 시군구")
    pop, codes, unmatched = match_population(sggu, kept)

    execute(conn, "DELETE FROM 인구 WHERE 통계연월 = %s", (STATS_YM,))
    insert_many(conn, "인구", ["시군구코드", "통계연월", "총인구수", "세대수"], pop)
    with conn.cursor() as cur:
        cur.executemany("UPDATE 시군구 SET 행정기관코드 = %s WHERE 시군구코드 = %s", codes)
    conn.commit()

    # 합격 기준용 수치
    to_int = lambda s: int(str(s).replace(",", ""))
    matched_sum = sum(p[2] for p in pop)
    kept_sum = int(kept["totNmprCnt"].map(to_int).sum())
    sido_sum = int(sido["totNmprCnt"].map(to_int).sum())
    hosp = {r["시군구코드"]: r["n"] for r in query(
        conn, "SELECT 시군구코드, COUNT(*) AS n FROM 병원 GROUP BY 시군구코드")}
    un_hosp = sum(hosp.get(u.split()[0], 0) for u in unmatched)
    per_sido = query(conn, "SELECT s.시도코드, SUM(i.총인구수) AS 합 FROM 인구 i JOIN 시군구 s "
                           "ON s.시군구코드 = i.시군구코드 WHERE i.통계연월 = %s GROUP BY s.시도코드", (STATS_YM,))
    empty = sorted(set(SIDO_SHORT) - {r["시도코드"] for r in per_sido if r["합"] and r["합"] > 0})
    diff = abs(matched_sum - sido_sum) / sido_sum * 100 if sido_sum else float("nan")

    lines = ["", f"## 인구 결합 ({STATS_YM}, 행정안전부)", "",
             f"- 시군구 행 {len(sgg)}개, 상위 시 제외 뒤 {len(kept)}개, 시도 합계 행 {len(sido)}개",
             f"- 인구 {len(pop)}행 적재, 행정기관코드 {len(codes)}개 채움",
             f"- 인구가 안 붙은 시군구 {len(unmatched)}개(병원 {un_hosp}곳): " + (", ".join(unmatched) or "없음"),
             f"- 결합 인구 합 {matched_sum:,}, 상위 시 제외 뒤 전체 합 {kept_sum:,}, 시도 합계 합 {sido_sum:,}"
             f" (차이 {diff:.3f}%)",
             f"- 인구 합이 0이거나 없는 시도: {empty or '없음'}",
             f"- 건너뛴 호출: {SKIPPED or '없음'}"]
    with open(ROOT / "결과" / "적재검증.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    conn.close()
    print("\n".join(lines))


if __name__ == "__main__":
    main()
