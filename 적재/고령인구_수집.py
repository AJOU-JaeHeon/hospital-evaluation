"""행정안전부 법정동별 성별·연령별 주민등록 인구수(공공데이터포털 15099158, CSV)에서 65세 이상을 시군구로 모은다.

파일은 사용자가 내려받기를 승인한 뒤 02_데이터/01_구현용/고령인구_15099158/에 둔 것을 읽는다. 키는 쓰지 않는다.
연령 구간 합산 규칙: 65세~109세 남자·여자 열과 '110세이상 남자'·'110세이상 여자' 열을 모두 더한다.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import connect, query  # noqa: E402
from 적재.정제 import (SIDO_SHORT, drop_parent_cities, hira_sggu_key,  # noqa: E402
                       mois_sggu_key, mois_sido_code)

SOURCE_URL = "https://www.data.go.kr/data/15099158/fileData.do"
CSV_DIR = ROOT.parent / "02_데이터" / "01_구현용" / "고령인구_15099158"
STATS_YM = "202609"  # 인구 표의 통계연월. 이 파일의 기준연월과 다를 수 있다.
ELDERLY_COLUMNS = ([f"{a}세{s}" for a in range(65, 110) for s in ("남자", "여자")]
                   + ["110세이상 남자", "110세이상 여자"])


def read_csv(path) -> pd.DataFrame:
    """CP949 CSV를 문자열로 읽는다. 숫자 열은 정수로 바꾼다."""
    df = pd.read_csv(path, encoding="cp949", dtype=str)
    missing = [c for c in ["기준연월", "시도명", "시군구명", "계"] + ELDERLY_COLUMNS if c not in df.columns]
    if missing:
        raise RuntimeError(f"CSV에 없는 열: {missing[:5]}")
    for c in ["계"] + ELDERLY_COLUMNS:
        df[c] = pd.to_numeric(df[c].str.replace(",", ""), errors="raise").astype(int)
    df["시군구명"] = df["시군구명"].fillna("").str.strip()
    return df


def base_month(df: pd.DataFrame) -> str:
    """파일의 기준연월(YYYYMM). 값이 하나가 아니면 오류."""
    months = {str(v).replace("-", "")[:6] for v in df["기준연월"].unique()}
    if len(months) != 1:
        raise RuntimeError(f"기준연월이 하나가 아니다: {sorted(months)}")
    return months.pop()


def sum_elderly(df: pd.DataFrame) -> pd.DataFrame:
    """법정동 행을 (시도, 시군구)로 모아 65세 이상(고령)과 계(총)를 낸다. 상위 시 행은 뺀다."""
    work = pd.DataFrame({"ctpvNm": df["시도명"], "sggNm": df["시군구명"],
                         "elderly": df[ELDERLY_COLUMNS].sum(axis=1), "total": df["계"]})
    grouped = work.groupby(["ctpvNm", "sggNm"], as_index=False, sort=False).sum()
    return drop_parent_cities(grouped).reset_index(drop=True)


def match_elderly(sggu: list[dict], grouped: pd.DataFrame):
    """(시도코드, 정규화 이름)으로 시군구와 맞춘다. (시군구코드→(고령, 총), 안 맞은 목록)."""
    index = {}
    for r in grouped.to_dict("records"):
        k = (mois_sido_code(r["ctpvNm"], r["sggNm"]), mois_sggu_key(r["sggNm"]))
        index.setdefault(k, []).append(r)
    result, unmatched = {}, []
    for s in sggu:
        k = (s["시도코드"], hira_sggu_key(SIDO_SHORT[s["시도코드"]], s["시군구명"]))
        hits = index.get(k, [])
        if len(hits) != 1:
            unmatched.append(f'{s["시군구코드"]} {s["시도코드"]} {s["시군구명"]} (대응 {len(hits)}건)')
            continue
        result[s["시군구코드"]] = (int(hits[0]["elderly"]), int(hits[0]["total"]))
    return result, unmatched


def fetch_elderly(path, sggu: list[dict]) -> tuple[dict[str, int], list[str], str]:
    """(시군구코드→65세 이상 인구, 안 맞은 목록, 파일 기준연월)."""
    df = read_csv(path)
    matched, unmatched = match_elderly(sggu, sum_elderly(df))
    return {k: v[0] for k, v in matched.items()}, unmatched, base_month(df)


SECTION = "## 고령 인구 결합"


def write_section(lines: list[str], path: Path | None = None) -> None:
    """적재검증.md에서 기존 고령 인구 절만 지우고 끝에 붙인다. 다른 절은 그대로 둔다."""
    path = path or ROOT / "결과" / "적재검증.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if "\n" + SECTION in text:
        head, _, tail = text.partition("\n" + SECTION)
        nxt = tail.find("\n## ")
        text = head + (tail[nxt:] if nxt >= 0 else "")
    path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(lines).strip("\n") + "\n", encoding="utf-8")


def main() -> None:
    files = sorted(CSV_DIR.glob("*.csv"))
    if len(files) != 1:
        raise SystemExit(f"{CSV_DIR}에 CSV가 하나여야 한다(지금 {len(files)}개)")
    path = files[0]
    df = read_csv(path)
    ym = base_month(df)
    grouped = sum_elderly(df)
    conn = connect()
    sggu = query(conn, "SELECT 시군구코드, 시도코드, 시군구명 FROM 시군구")
    matched, unmatched = match_elderly(sggu, grouped)

    with conn.cursor() as cur:
        cur.execute("UPDATE 인구 SET 고령인구수 = NULL WHERE 통계연월 = %s", (STATS_YM,))
        cur.executemany("UPDATE 인구 SET 고령인구수 = %s WHERE 시군구코드 = %s AND 통계연월 = %s",
                        [(v[0], k, STATS_YM) for k, v in matched.items()])
    conn.commit()

    filled = query(conn, "SELECT COUNT(*) n, SUM(고령인구수) e, SUM(총인구수) t FROM 인구 "
                         "WHERE 통계연월 = %s AND 고령인구수 IS NOT NULL", (STATS_YM,))[0]
    elderly_sum = sum(v[0] for v in matched.values())
    file_total_sum = sum(v[1] for v in matched.values())
    all_elderly, all_total = int(grouped["elderly"].sum()), int(grouped["total"].sum())
    hosp = {r["시군구코드"]: r["n"] for r in query(
        conn, "SELECT 시군구코드, COUNT(*) AS n FROM 병원 GROUP BY 시군구코드")}
    un_hosp = sum(hosp.get(u.split()[0], 0) for u in unmatched)
    size_mb = path.stat().st_size / 1e6
    lines = ["", f"{SECTION} (65세 이상, 행정안전부 15099158)", "",
             f"- 원천: {SOURCE_URL}, 파일 `{path.name}` ({size_mb:.1f} MB, {len(df):,}행, 법정동 단위, 1세 단위 연령)",
             f"- 파일 기준연월 {ym[:4]}-{ym[4:]}. 기존 `인구`의 통계연월은 {STATS_YM}이다."
             + (" 기준 월이 다르다. 받을 수 있는 최신 파일이 이것 하나여서 그대로 썼고, 총인구(202609, API)와 "
                "고령 인구(202610, 파일)는 한 달 차이가 난다." if ym != STATS_YM else ""),
             "- 합산 규칙: 65세~109세 남자·여자 열과 110세이상 남자·여자 열을 모두 더하고, 법정동 행을 (시도, 시군구)로 모은 뒤 상위 시 행을 뺀다.",
             f"- 모은 시군구 {len(grouped)}개, 시군구 표 {len(sggu)}개 중 대응 {len(matched)}개, `인구.고령인구수` 채움 {filled['n']}행",
             f"- 대응하지 못한 시군구 {len(unmatched)}개(병원 {un_hosp}곳): " + (", ".join(unmatched) or "없음"),
             f"- 대응한 시군구의 고령 인구 합 {elderly_sum:,} (파일 전체 {all_elderly:,})",
             f"- 전국 고령 비율(같은 파일 기준, 대응 시군구): {elderly_sum / file_total_sum:.2%} "
             f"= {elderly_sum:,} / {file_total_sum:,}; 파일 전체 {all_elderly / all_total:.2%}",
             f"- `인구.총인구수`(202609) 대비: {filled['e'] / filled['t']:.2%} = {int(filled['e']):,} / {int(filled['t']):,}"]
    write_section(lines)
    conn.close()
    print("\n".join(lines))


if __name__ == "__main__":
    main()
