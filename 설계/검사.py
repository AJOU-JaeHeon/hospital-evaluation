"""설계 문서 검사기. 요구 사항 명세서부터 테이블 명세서까지 추적성을 확인한다.

사용: python -m 설계.검사
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESIGN_DIR = ROOT / "설계"
# 원본 데이터 폴더(다른 Task가 가져다 쓴다)
DATA_DIR = ROOT.parent / "02_데이터" / "01_구현용"

# 데이터 요구가 아닌 명세서 그룹(C2에서 제외)
EXEMPT_GROUPS = {"화면", "제약"}

# 모호어 정규식. C14는 문장마다 식을 하나씩 re.search 한다.
VAGUE_WORDS = [
    r"(?<![가-힣0-9])등(?:을|의|이|과|은|에|으로|도|만|에서)?(?![가-힣])",
    r"(?<![가-힣0-9])약(?![가-힣])",
    "적절",
    "충분히",
    "빠르게",
]

SOURCES = {"현행업무", "문서", "벤치마킹", "시나리오", "면담", "과제조건", "프로토타입", "검토", "제안서"}
KINDS_REQ = {"데이터", "처리", "제약"}
RESULTS = {"반영", "수정", "제외"}
VERDICTS = {"있음", "일부", "없음", "계산", "입력"}
PROC_KINDS = {"조회", "갱신", "적재", "분석"}
NOUN_KINDS = {"개체", "속성", "키속성", "관계속성", "제외"}
CARDS = {"1:1", "1:n", "n:m"}
PARTS = {"필수", "선택"}


def read_requirements(path: Path) -> dict[int, tuple[str, str]]:
    """명세서를 {번호: (그룹, 문장)}으로 읽는다. 형식이 틀리면 ValueError."""
    out: dict[int, tuple[str, str]] = {}
    group = None
    last = 0
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^###\s*\[(.+?)\]\s*$", line)
        if m:
            group = m.group(1)
            continue
        m = re.match(r"^(\d+)\. (.*)$", line)
        if not m:
            continue
        n = int(m.group(1))
        if group is None:
            raise ValueError(f"{n}번 문장이 첫 그룹 줄보다 앞에 있음")
        if n in out:
            raise ValueError(f"{n}번 문장이 중복됨")
        if n <= last:
            raise ValueError(f"{n}번 문장이 오름차순이 아님")
        out[n] = (group, m.group(2).strip())
        last = n
    return out


def read_csv(path: Path) -> list[dict[str, str]]:
    """CSV(utf-8-sig)를 읽는다. 빈칸은 ""."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items() if k is not None}
                for row in csv.DictReader(f)]


def parse_refs(s: str) -> list[int]:
    """문장번호 칸('4,6' 또는 '4, 6')을 정수 목록으로. 빈칸은 []. 그 밖은 ValueError."""
    s = s.strip()
    if not s:
        return []
    out = []
    for part in s.split(","):
        part = part.strip()
        if not re.fullmatch(r"\d+", part):
            raise ValueError(f"문장번호 칸을 읽을 수 없음: {s!r}")
        out.append(int(part))
    return out


def _refs(s: str) -> list[int]:
    """다른 규칙용: 읽을 수 없는 칸은 빈 목록(C1이 따로 보고한다)."""
    try:
        return parse_refs(s)
    except ValueError:
        return []


def _split_attrs(s: str) -> list[str]:
    return [a.strip() for a in s.split(";") if a.strip()]


def _norm_type(t: str) -> str:
    return re.sub(r"\s+", "", t).lower()


def check_design(d: Path = DESIGN_DIR) -> list[str]:
    d = Path(d)
    errs: list[str] = []

    def load(name):
        p = d / name
        return read_csv(p) if p.exists() else None

    req = None
    if (d / "01_요구사항명세서.md").exists():
        try:
            req = read_requirements(d / "01_요구사항명세서.md")
        except ValueError as e:
            return [f"C1: 명세서 형식 오류 — {e}"]

    proc = load("01_처리요구.csv")
    trace = load("01_추적표.csv")
    ents = load("02_개체속성.csv")
    rels = load("02_관계.csv")
    rules = load("04_변환규칙.csv")
    cols = load("05_테이블명세서.csv")
    orig = load("01_원요구.csv")
    maps = load("01_원천대응.csv")

    # C1 문장번호 칸이 읽히고 명세서에 있다
    if req is not None:
        for name, rows in [("01_처리요구", proc), ("01_추적표", trace), ("02_개체속성", ents),
                           ("02_관계", rels), ("05_테이블명세서", cols)]:
            for i, r in enumerate(rows or [], start=2):
                try:
                    nums = parse_refs(r.get("문장번호", ""))
                except ValueError as e:
                    errs.append(f"C1: {name} {i}행 — {e}")
                    continue
                for n in nums:
                    if n not in req:
                        errs.append(f"C1: {name} {i}행의 문장번호 {n}이 명세서에 없음")

    # 개체·관계 정보(C3~C8 공용)
    entities = {r["소속"] for r in ents or [] if r.get("분류") == "개체"}
    rel_names = {r["관계명"] for r in rels or []}

    # C2 데이터 문장은 개체속성 또는 관계에서 참조된다
    if req is not None and ents is not None and rels is not None:
        used = {n for r in ents + rels for n in _refs(r.get("문장번호", ""))}
        for n, (g, _) in req.items():
            if g not in EXEMPT_GROUPS and n not in used:
                errs.append(f"C2: 문장 {n}(그룹 {g})을 개체·속성·관계에서 참조하지 않음")

    # C3 개체속성 값
    if ents is not None and rels is not None:
        for r in ents:
            k, name = r["분류"], r["명사"]
            if k not in NOUN_KINDS:
                errs.append(f"C3: '{name}'의 분류 '{k}'이 올바르지 않음")
            elif k in ("속성", "키속성") and r["소속"] not in entities:
                errs.append(f"C3: {k} '{name}'의 소속 '{r['소속']}'이 개체가 아님")
            elif k == "관계속성" and r["소속"] not in rel_names:
                errs.append(f"C3: 관계속성 '{name}'의 소속 '{r['소속']}'이 관계명이 아님")
            elif k == "제외" and not r["비고"]:
                errs.append(f"C3: 제외 '{name}'에 사유(비고)가 없음")

    # C4 관계 값
    if ents is not None and rels is not None:
        seen = set()
        for r in rels:
            n = r["관계명"]
            if n in seen:
                errs.append(f"C4: 관계명 '{n}'이 중복됨")
            seen.add(n)
            if r["대응수"] not in CARDS:
                errs.append(f"C4: 관계 '{n}'의 대응수 '{r['대응수']}'이 올바르지 않음")
            for c in ("개체1참여", "개체2참여"):
                if r[c] not in PARTS:
                    errs.append(f"C4: 관계 '{n}'의 {c} '{r[c]}'이 올바르지 않음")
            if r["약한개체관계"] not in ("Y", "N"):
                errs.append(f"C4: 관계 '{n}'의 약한개체관계 '{r['약한개체관계']}'이 올바르지 않음")
            for c in ("개체1", "개체2"):
                if r[c] not in entities:
                    errs.append(f"C4: 관계 '{n}'의 {c} '{r[c]}'이 개체가 아님")
            if r["대응수"] == "n:m" and not r["릴레이션명"]:
                errs.append(f"C4: n:m 관계 '{n}'에 릴레이션명이 없음")
            if r["약한개체관계"] == "Y" and r["개체2참여"] != "필수":
                errs.append(f"C4: 약한 개체 관계 '{n}'의 개체2 참여가 필수가 아님")

    # 04 색인: 관계명별 규칙
    rule_rows = rules or []

    # C5 변환 규칙 행
    if ents is not None and rels is not None and rules is not None:
        for e in sorted(entities):
            if not any(x["규칙"] == "1" and x["릴레이션"] == e for x in rule_rows):
                errs.append(f"C5: 개체 '{e}'에 규칙 1 행이 없음")
        for r in rels:
            n, c = r["관계명"], r["대응수"]
            if c == "1:n":
                want = "3-2" if r["약한개체관계"] == "Y" else "3-1"
                got = [x for x in rule_rows if x["원천"] == n and x["릴레이션"] == r["개체2"]]
                if not got:
                    errs.append(f"C5: 관계 '{n}'(1:n)에 규칙 {want} 행이 없음")
                elif not any(x["규칙"] == want for x in got):
                    errs.append(f"C5: 관계 '{n}'(1:n)의 규칙이 {want}가 아님")
            elif c == "n:m":
                if not any(x["규칙"] == "2" and x["원천"] == n and x["릴레이션"] == r["릴레이션명"]
                           for x in rule_rows):
                    errs.append(f"C5: 관계 '{n}'(n:m)에 규칙 2 행이 없음")

    # 05 색인
    table_cols: dict[str, dict[str, dict]] = {}
    for r in cols or []:
        table_cols.setdefault(r["테이블"], {})[r["속성"]] = r

    # C6 테이블 집합 일치
    if cols is not None and rules is not None:
        t05, t04 = set(table_cols), {x["릴레이션"] for x in rule_rows}
        for t in sorted(t04 - t05):
            errs.append(f"C6: 릴레이션 '{t}'이 테이블 명세서에 없음")
        for t in sorted(t05 - t04):
            errs.append(f"C6: 테이블 '{t}'이 변환 규칙에 없음")

    # C7 속성 ↔ 열
    if ents is not None and rels is not None and cols is not None:
        rel_attrs = {r["관계명"]: _split_attrs(r["관계속성"]) for r in rels}
        for e in ents:
            if e["분류"] in ("속성", "키속성") and e["소속"] in entities:
                t = table_cols.get(e["소속"])
                col = (t or {}).get(e["속성명"])
                if t is None:
                    errs.append(f"C7: 개체 '{e['소속']}'의 테이블이 없음")
                elif col is None:
                    errs.append(f"C7: 개체 '{e['소속']}'의 속성 '{e['속성명']}'이 테이블의 열에 없음")
                elif e["분류"] == "키속성" and col["기본키"] != "PK":
                    errs.append(f"C7: 키속성 '{e['소속']}.{e['속성명']}'이 기본키 PK가 아님")
        for n, attrs in rel_attrs.items():
            rows = {e["속성명"] for e in ents if e["분류"] == "관계속성" and e["소속"] == n}
            if rows != set(attrs):
                errs.append(f"C7: 관계 '{n}'의 관계속성 칸과 개체속성의 관계속성 행이 다름")
        # 관계속성이 놓일 테이블
        holder: dict[str, set] = {}
        for r in rels:
            if r["대응수"] == "n:m":
                target = r["릴레이션명"]
            elif r["대응수"] == "1:n":
                target = r["개체2"]
            else:
                continue
            holder.setdefault(target, set()).update(rel_attrs[r["관계명"]])
            for a in rel_attrs[r["관계명"]]:
                if a not in table_cols.get(target, {}):
                    errs.append(f"C7: 관계 '{r['관계명']}'의 관계속성 '{a}'이 테이블 '{target}'의 열에 없음")
        entity_attrs = {en: {e["속성명"] for e in ents if e["소속"] == en and e["분류"] in ("속성", "키속성")}
                        for en in entities}
        nm_tables = {r["릴레이션명"] for r in rels if r["대응수"] == "n:m"}
        for t, cs in table_cols.items():
            if t in entities:
                allowed = entity_attrs[t] | holder.get(t, set())
            elif t in nm_tables:
                allowed = holder.get(t, set())
            else:
                continue
            for c, row in cs.items():
                if not row["외래키"] and c not in allowed:
                    errs.append(f"C7: 테이블 '{t}'의 열 '{c}'에 대응하는 속성 행이 없음")

    # C8 관계의 외래키
    if rels is not None and rules is not None and cols is not None:
        def fk_cols(table, ref_table):
            return [row for row in table_cols.get(table, {}).values()
                    if row["외래키"].split(".")[0] == ref_table]
        for r in rels:
            n = r["관계명"]
            if r["대응수"] == "1:n":
                fks = fk_cols(r["개체2"], r["개체1"])
                if not fks:
                    errs.append(f"C8: 관계 '{n}'의 테이블 '{r['개체2']}'에 '{r['개체1']}' 참조 외래키가 없음")
                elif any(x["규칙"] == "3-2" for x in rule_rows if x["원천"] == n) \
                        and not any(f["기본키"] == "PK" for f in fks):
                    errs.append(f"C8: 관계 '{n}'(3-2)의 외래키 열이 PK가 아님")
            elif r["대응수"] == "n:m":
                for ent in (r["개체1"], r["개체2"]):
                    fks = fk_cols(r["릴레이션명"], ent)
                    if not fks:
                        errs.append(f"C8: 관계 릴레이션 '{r['릴레이션명']}'에 '{ent}' 참조 외래키가 없음")
                    elif not all(f["기본키"] == "PK" for f in fks):
                        errs.append(f"C8: 관계 릴레이션 '{r['릴레이션명']}'의 '{ent}' 참조 열이 PK가 아님")

    # C9 테이블 명세서 값
    if cols is not None:
        for r in cols:
            t, c = r["테이블"], r["속성"]
            if r["널허용"] not in ("Y", "N"):
                errs.append(f"C9: {t}.{c}의 널허용 '{r['널허용']}'이 올바르지 않음")
            if r["기본키"] not in ("PK", ""):
                errs.append(f"C9: {t}.{c}의 기본키 '{r['기본키']}'이 올바르지 않음")
            if r["기본키"] == "PK" and r["널허용"] != "N":
                errs.append(f"C9: PK 열 {t}.{c}의 널허용이 N이 아님")
            if r["외래키"]:
                rt, _, rc = r["외래키"].partition(".")
                ref = table_cols.get(rt, {}).get(rc)
                if ref is None:
                    errs.append(f"C9: {t}.{c}의 외래키 '{r['외래키']}'이 테이블 명세서에 없음")
                elif _norm_type(ref["데이터타입"]) != _norm_type(r["데이터타입"]):
                    errs.append(f"C9: {t}.{c}의 데이터타입이 참조 열 {r['외래키']}와 다름")
            if not r["문장번호"].strip():
                errs.append(f"C9: {t}.{c}에 문장번호가 없음")

    # C10 추적표
    orig_ids = {r["원요구ID"] for r in orig or []}
    if req is not None and trace is not None and orig is not None:
        for r in trace:
            for n in _refs(r["문장번호"]):
                if n not in req:
                    errs.append(f"C10: 추적표의 문장번호 {n}이 명세서에 없음")
            if r["원요구ID"] not in orig_ids:
                errs.append(f"C10: 추적표의 원요구ID '{r['원요구ID']}'이 원요구에 없음")
        traced = {_n for r in trace for _n in _refs(r["문장번호"])}
        for n in req:
            if n not in traced:
                errs.append(f"C10: 문장 {n}이 추적표에 없음(출처 원요구 없음)")

    # C11 원요구 값과 추적 관계
    if orig is not None and trace is not None:
        traced_ids = {r["원요구ID"] for r in trace}
        for r in orig:
            i = r["원요구ID"]
            if r["출처"] not in SOURCES:
                errs.append(f"C11: {i}의 출처 '{r['출처']}'이 올바르지 않음")
            if r["분류"] not in KINDS_REQ:
                errs.append(f"C11: {i}의 분류 '{r['분류']}'이 올바르지 않음")
            if r["처리결과"] not in RESULTS:
                errs.append(f"C11: {i}의 처리결과 '{r['처리결과']}'이 올바르지 않음")
                continue
            if r["처리결과"] in ("반영", "수정") and i not in traced_ids:
                errs.append(f"C11: {r['처리결과']} 원요구 {i}이 추적표에 나오지 않음")
            if r["처리결과"] == "제외" and i in traced_ids:
                errs.append(f"C11: 제외 원요구 {i}이 추적표에 나옴")
            if r["처리결과"] in ("수정", "제외") and not r["사유"]:
                errs.append(f"C11: {r['처리결과']} 원요구 {i}에 사유가 없음")

    # C12 처리 요구
    if proc is not None and req is not None:
        covered = set()
        for r in proc:
            if r["종류"] not in PROC_KINDS:
                errs.append(f"C12: {r['처리ID']}의 종류 '{r['종류']}'이 올바르지 않음")
            for n in _refs(r["문장번호"]):
                covered.add(n)
                if n not in req:
                    errs.append(f"C12: {r['처리ID']}의 문장번호 {n}이 명세서에 없음")
        for n, (g, _) in req.items():
            if g == "화면" and n not in covered:
                errs.append(f"C12: 화면 문장 {n}에 처리 요구 행이 없음")

    # C13 원천 대응
    if orig is not None and maps is not None:
        by_id: dict[str, list[str]] = {}
        for r in maps:
            if r["판정"] not in VERDICTS:
                errs.append(f"C13: {r['원요구ID']}의 판정 '{r['판정']}'이 올바르지 않음")
            by_id.setdefault(r["원요구ID"], []).append(r["판정"])
        for r in orig:
            if r["분류"] != "데이터":
                continue
            i, vs = r["원요구ID"], by_id.get(r["원요구ID"], [])
            if not vs:
                errs.append(f"C13: 데이터 원요구 {i}에 원천대응 행이 없음")
            elif r["처리결과"] in ("반영", "수정") and any(v not in ("있음", "일부", "계산", "입력") for v in vs):
                errs.append(f"C13: {r['처리결과']} 원요구 {i}에 원천이 없는(또는 올바르지 않은) 판정이 있음")

    # C14 모호어
    if req is not None:
        for n, (_, s) in req.items():
            for pat in VAGUE_WORDS:
                m = re.search(pat, s)
                if m:
                    errs.append(f"C14: 문장 {n}에 모호어 '{m.group(0)}'")

    return errs


if __name__ == "__main__":
    problems = check_design()
    for p in problems:
        print(p)
    print(f"오류 {len(problems)}개")
    sys.exit(1 if problems else 0)
