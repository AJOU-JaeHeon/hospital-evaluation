"""원본 데이터의 열 목록과 채움률을 센다(기존 문서 파악, 교재 8장 p9).

사용: python -m 설계.원천확인  →  설계/01_원천목록.csv (원천, 열, 행수, 채움률)
값 자체는 쓰지 않는다.
"""
import csv
import json

import pandas as pd

from 설계.검사 import DATA_DIR, DESIGN_DIR

OUT = DESIGN_DIR / "01_원천목록.csv"


def fill_rate(s: pd.Series) -> float:
    """결측(None·NaN)과 공백만 있는 문자열을 빈 값으로 보고, 채워진 비율(소수 3자리)."""
    if len(s) == 0:
        return 0.0
    blank = s.map(lambda v: isinstance(v, str) and v.strip() == "")
    filled = s.notna() & ~blank
    return round(float(filled.mean()), 3)


def inventory(df: pd.DataFrame, source: str) -> list[dict]:
    """열마다 {원천, 열, 행수, 채움률}."""
    return [{"원천": source, "열": str(c), "행수": len(df), "채움률": fill_rate(df[c])}
            for c in df.columns]


def _read_csv(path, encoding):
    # 모든 값을 문자로 읽고, 빈칸만 빈 값으로 본다("NA" 같은 글자를 결측으로 바꾸지 않는다)
    return pd.read_csv(path, encoding=encoding, dtype=str, keep_default_na=False)


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return pd.DataFrame(json.load(f))


def sources():
    """(원천 이름, 읽는 함수) 목록. 경로는 DATA_DIR 아래, 찾기는 Path.glob."""
    out = []
    for p in sorted((DATA_DIR / "파일_전국병의원약국현황_20260930").glob("*.csv")):
        out.append((p.name, lambda p=p: _read_csv(p, "cp949")))
    for p in sorted((DATA_DIR / "빅데이터개방시스템_질병통계").glob("HIRA_3단상병_요양기관소재지별_2021_2025.csv")):
        out.append((p.name, lambda p=p: _read_csv(p, "utf-8-sig")))
    for name in ("병원평가_전체.json", "병원정보_전체.json"):
        for p in (DATA_DIR / "api_20261103").glob(name):
            out.append((p.name, lambda p=p: _read_json(p)))
    return out


def main():
    rows = []
    for name, load in sources():
        df = load()
        print(f"{name}: {len(df):,}행, {len(df.columns)}열")
        rows += inventory(df, name)
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["원천", "열", "행수", "채움률"])
        w.writeheader()
        w.writerows(rows)
    print(f"{OUT.name}: {len(rows)}행")


if __name__ == "__main__":
    main()
