"""관계 참여 비율을 원본 데이터에서 센다(참여 특성 판정의 근거 자료).

참여(필수/선택)는 명세서 문장으로 정한다(교재 4장 p34). 이 스크립트의 데이터 판정은
근거로만 `02_참여판정.md`에 적는다.

사용: python -m 설계.참여판정
"""
import csv
import json
import re
from collections.abc import Iterable
from pathlib import Path

from 설계.검사 import DATA_DIR, DESIGN_DIR, read_csv

HOSP_DIR = DATA_DIR / "파일_전국병의원약국현황_20260930"
F_HOSP = HOSP_DIR / "1.병원정보서비스(2026.9.).csv"
F_DEPT = HOSP_DIR / "5.의료기관별상세정보서비스_03_진료과목정보(2026.9.).csv"
F_EQUIP = HOSP_DIR / "7.의료기관별상세정보서비스_05_의료장비정보(2026.9.).csv"
F_NURSE = HOSP_DIR / "9.의료기관별상세정보서비스_07_간호등급정보(2026.9.).csv"
F_EVAL = DATA_DIR / "api_20261103" / "병원평가_전체.json"

OUT = DESIGN_DIR / "02_참여판정.md"

# 개체 목록을 참여 쌍과 같은 원본 파일에서 뽑은 (관계 양끝, 개체). 데이터로는 구조상 늘 100%다.
SAME_SOURCE = {
    ("시도", "시군구"): {"시도", "시군구"},
    ("시군구", "병원"): {"시군구", "병원"},
    ("종별", "병원"): {"종별", "병원"},
    ("병원", "진료과목"): {"진료과목"},
    ("병원", "장비"): {"장비"},
    ("병원", "간호등급유형"): {"간호등급유형"},
    ("병원", "평가항목"): {"평가항목"},
}


def is_total(all_keys: Iterable[str], participating: Iterable[str]) -> str:
    """모든 키가 참여하면 "필수", 아니면 "선택"(데이터 판정용)."""
    return "필수" if set(all_keys) <= set(participating) else "선택"


def _rows(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="cp949", newline="") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def _load() -> dict[tuple[str, str], tuple[str, set, set, set]]:
    """(개체1, 개체2) → (원본 이름, 개체1 전체, 개체2 전체, 참여 쌍)."""
    hosp = _rows(F_HOSP)
    sido = {r["시도코드"] for r in hosp}
    sigungu = {r["시군구코드"] for r in hosp}
    kind = {r["종별코드"] for r in hosp}
    # 병원: 좌표가 있는 기관
    h_rows = [r for r in hosp if r["좌표(X)"] and r["좌표(Y)"]]
    hospital = {r["암호화요양기호"] for r in h_rows}

    dept_rows = _rows(F_DEPT)
    equip_rows = _rows(F_EQUIP)
    nurse_rows = _rows(F_NURSE)
    dept = {r["진료과목코드"] for r in dept_rows}
    equip = {r["장비코드"] for r in equip_rows}
    nurse = {r["유형코드"] for r in nurse_rows}

    evals = json.loads(F_EVAL.read_text(encoding="utf-8"))
    items, eval_pairs = set(), set()
    for rec in evals:
        for k, v in rec.items():
            m = re.fullmatch(r"asmGrd(\d\d)", k)
            if not m:
                continue
            items.add(m.group(1))
            if v is not None and str(v).strip() != "":
                eval_pairs.add((rec.get("ykiho", ""), m.group(1)))

    n_hosp = F_HOSP.name
    return {
        ("시도", "시군구"): (n_hosp, sido, sigungu,
                          {(r["시도코드"], r["시군구코드"]) for r in hosp}),
        ("시군구", "병원"): (n_hosp, sigungu, hospital,
                          {(r["시군구코드"], r["암호화요양기호"]) for r in h_rows}),
        ("종별", "병원"): (n_hosp, kind, hospital,
                         {(r["종별코드"], r["암호화요양기호"]) for r in h_rows}),
        ("병원", "진료과목"): (F_DEPT.name, hospital, dept,
                           {(r["암호화요양기호"], r["진료과목코드"]) for r in dept_rows}),
        ("병원", "장비"): (F_EQUIP.name, hospital, equip,
                         {(r["암호화요양기호"], r["장비코드"]) for r in equip_rows}),
        ("병원", "간호등급유형"): (F_NURSE.name, hospital, nurse,
                             {(r["암호화요양기호"], r["유형코드"]) for r in nurse_rows}),
        ("병원", "평가항목"): (F_EVAL.parent.name + "/" + F_EVAL.name, hospital, items, eval_pairs),
    }


def _load_ltc() -> dict[str, tuple[str, set, set, set]]:
    """관계명 → (원본 이름, 개체1 전체, 개체2 전체, 참여 쌍). 장기요양 엑셀(req-v4). 파일이 없으면 빈 사전.

    요양기관 전체는 일반현황의 기관코드, 유형 전체는 입소인원과 인력현황에 나온 유형코드의 합집합이다.
    """
    from 설계.원천확인 import LTC_XLSX_COPY, LTC_XLSX_NAME, read_xlsx
    path = LTC_XLSX_COPY if LTC_XLSX_COPY.exists() else DATA_DIR.parent / LTC_XLSX_NAME
    if not path.exists():
        return {}
    sheets = read_xlsx(path)
    inst = set(sheets["일반현황"]["장기요양기관코드"])
    cap, staff = sheets["입소인원"], sheets["인력현황"]
    types = set(cap["기관유형코드"]) | set(staff["기관유형코드"])
    src = "장기요양_시설별현황_20260610.xlsx"
    return {
        "정원보유": (f"{src}#입소인원", inst, types,
                  set(zip(cap["장기요양기관코드"], cap["기관유형코드"]))),
        "인력배치": (f"{src}#인력현황", inst, types,
                  set(zip(staff["장기요양기관코드"], staff["기관유형코드"]))),
    }


def main() -> None:
    rels = read_csv(DESIGN_DIR / "02_관계.csv")
    data = _load()
    ltc = _load_ltc()
    lines = [
        "# 2단계 개념적 설계 — 참여 특성 데이터 근거",
        "",
        "`python -m 설계.참여판정`이 만든 파일이다. 손으로 고치지 않는다.",
        "",
        "- 참여(필수/선택)는 명세서 문장으로 정한다(교재 4장 p34). 이 표의 데이터 판정은 근거로만 쓴다.",
        "- 전체 수: 원본에서 뽑은 개체 키의 고유 개수. 병원은 `1.병원정보서비스`에서 좌표(X)·좌표(Y)가 모두 있는 암호화요양기호다.",
        "- 참여 수: 전체 목록 안의 키 중 상대 개체 키와 쌍으로 원본에 나온 것의 개수. 쌍은 양쪽 키가 모두 전체 목록에 있는 것만 센다.",
        "- 데이터 판정: 전체 수 = 참여 수이면 필수, 아니면 선택.",
        "- `*`: 개체 목록과 참여 쌍을 같은 원본 파일에서 뽑은 칸이다. 구조상 100%가 나오므로 근거가 되지 못한다(아래 절).",
        "- 명세서 판정: `02_관계.csv`의 개체1참여·개체2참여 값.",
        "",
        "| 관계명 | 개체 | 원본 | 전체 수 | 참여 수 | 데이터 판정 | 명세서 판정 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rels:
        e1, e2 = r["개체1"], r["개체2"]
        spec = {e1: r["개체1참여"], e2: r["개체2참여"]}
        if r["관계명"] in ltc:
            src, all1, all2, pairs = ltc[r["관계명"]]
            same = {"요양기관유형"} if r["관계명"] == "인력배치" else set()
        elif (e1, e2) in data:
            src, all1, all2, pairs = data[(e1, e2)]
            same = SAME_SOURCE[(e1, e2)]
        else:
            src = None
        if src is None:
            for e in (e1, e2):
                lines.append(f"| {r['관계명']} | {e} | 없음 — 명세서 판정 |  |  |  | {spec[e]} |")
            continue
        pairs = {(a, b) for a, b in pairs if a in all1 and b in all2}
        for e, keys, part in ((e1, all1, {a for a, _ in pairs}), (e2, all2, {b for _, b in pairs})):
            judged = is_total(keys, part)
            if e in same:
                judged += "*"
            lines.append(f"| {r['관계명']} | {e} | `{src}` | {len(keys)} | {len(keys & part)} | {judged} | {spec[e]} |")
    lines += [
        "",
        "## 목록을 같은 원본에서 뽑은 개체(`*`)",
        "",
        "아래 개체는 전체 목록을 참여 쌍과 같은 원본 파일에서 뽑았다. 그래서 데이터로는 늘 100%가 나온다. 데이터만으로 필수라고 하지 않는다.",
        "",
        "- 소속·소재·분류의 시도·시군구·종별·병원: 목록과 쌍을 모두 `1.병원정보서비스`에서 뽑았다.",
        "- 진료과목·장비·간호등급유형: 각 상세정보 파일의 코드 열에서 뽑았다(쌍도 같은 파일). 이 관계의 병원 쪽은 목록(병원정보)과 쌍(상세정보)의 원본이 달라 `*`가 없다.",
        "- 평가항목: 평가 JSON의 `asmGrdNN` 열 이름에서 뽑았다(쌍도 같은 파일).",
        "- 요양기관유형(인력배치): 유형 목록을 입소인원과 인력현황의 유형코드 합집합으로 뽑았고, 인력현황이 그 목록 전부를 덮는다. 구조상 100%라 근거가 되지 못한다.",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"저장: {OUT}")


if __name__ == "__main__":
    main()
