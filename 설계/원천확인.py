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


# 장기요양기관 시설별 현황(req-v4 원천 ①). 원본 엑셀은 02_데이터 바로 아래에 있고, Task 25가
# 01_구현용/장기요양_20260610/시설별현황.xlsx로 복사한다. 복사본이 있으면 그것을, 없으면 원본을 읽는다.
LTC_XLSX_NAME = "국민건강보험공단_장기요양기관 시설별 현황_20260610.xlsx"
LTC_XLSX_COPY = DATA_DIR / "장기요양_20260610" / "시설별현황.xlsx"
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _col_index(ref: str) -> int:
    """셀 주소 'AB12'의 열 번호(0부터)."""
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + ord(ch.upper()) - 64
    return n - 1


def read_xlsx(path) -> dict[str, pd.DataFrame]:
    """엑셀 파일을 표준 라이브러리(zipfile, xml)만으로 읽는다. 시트 이름 → DataFrame(모두 문자).

    첫 줄이 열 이름이다. 빈 칸은 빈 문자열이다. 설치가 필요한 openpyxl을 쓰지 않는다.
    """
    import zipfile
    import xml.etree.ElementTree as ET

    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            for _, el in ET.iterparse(z.open("xl/sharedStrings.xml")):
                if el.tag == _NS + "si":
                    shared.append("".join(t.text or "" for t in el.iter(_NS + "t")))
                    el.clear()
        rels = {r.get("Id"): r.get("Target")
                for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        out: dict[str, pd.DataFrame] = {}
        for s in ET.fromstring(z.read("xl/workbook.xml")).find(_NS + "sheets"):
            rows: list[list[str]] = []
            for _, el in ET.iterparse(z.open("xl/" + rels[s.get(_RID)])):
                if el.tag != _NS + "row":
                    continue
                cells: dict[int, str] = {}
                for c in el.iter(_NS + "c"):
                    t = c.get("t")
                    v = c.find(_NS + "v")
                    if t == "s" and v is not None:
                        val = shared[int(v.text)]
                    elif t == "inlineStr":
                        val = "".join(x.text or "" for x in c.iter(_NS + "t"))
                    else:
                        val = v.text if v is not None and v.text is not None else ""
                    cells[_col_index(c.get("r"))] = val
                if not any(cells.values()):
                    el.clear()
                    continue        # 서식만 있고 값이 없는 줄
                width = max(cells) + 1
                rows.append([cells.get(i, "") for i in range(width)])
                el.clear()
            head = rows[0]
            body = [r + [""] * (len(head) - len(r)) for r in rows[1:]]
            out[s.get("name")] = pd.DataFrame(body, columns=head, dtype=str)
    return out


def _ltc_sources():
    """장기요양 엑셀의 시트마다 (이름, 읽는 함수). 파일이 없으면 빈 목록."""
    path = LTC_XLSX_COPY if LTC_XLSX_COPY.exists() else DATA_DIR.parent / LTC_XLSX_NAME
    if not path.exists():
        return []
    cache: dict = {}

    def sheet(name):
        if "all" not in cache:
            cache["all"] = read_xlsx(path)
        return cache["all"][name]

    names = ["일반현황", "입소인원", "인력현황", "기관유형코드 정의"]
    return [(f"장기요양_시설별현황_20260610.xlsx#{n}", lambda n=n: sheet(n)) for n in names]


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
    return out + _ltc_sources()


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
