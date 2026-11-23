"""3단계 논리적 설계 문서를 만든다(교재 8장 p35~64).

- 04_변환규칙.csv → 04_변환규칙적용.md (교재 p55~61처럼 STEP 1~5 순서)
- 05_테이블명세서.csv → 05_테이블명세서.md (교재 p63 그림 8-48 형식)

사용: python -m 설계.render
"""
from 설계.검사 import DESIGN_DIR, read_csv

# STEP 번호 → (규칙 번호 접두, 제목, 해당 없을 때 문구). 교재 p36: 해당 없는 규칙은 "적용할 필요가 없음"
STEPS = [
    ("1", "규칙 1: 모든 개체는 릴레이션으로 변환한다(p37)",
     "개체가 없으므로 규칙 1은 적용할 필요가 없음"),
    ("2", "규칙 2: 다대다 관계는 릴레이션으로 변환한다(p40)",
     "다대다 관계가 없으므로 규칙 2는 적용할 필요가 없음"),
    ("3", "규칙 3: 일대다 관계는 외래키로 표현한다(3-1 p43, 3-2 p44)",
     "일대다 관계가 없으므로 규칙 3은 적용할 필요가 없음"),
    ("4", "규칙 4: 일대일 관계는 외래키로 표현한다(4-1 p46, 4-2 p47, 4-3 p48)",
     "일대일 관계가 없으므로 규칙 4는 적용할 필요가 없음"),
    ("5", "규칙 5: 다중 값 속성은 독립 릴레이션으로 변환한다(p49~52)",
     "다중 값 속성이 없으므로 규칙 5는 적용할 필요가 없음"),
]

SPEC_HEAD = "| 속성 이름 | 데이터 타입 | 널 허용 여부 | 기본값 | 기본키 | 외래키 | 제약조건 |"


def _cell(s: str) -> str:
    """마크다운 표 칸 안의 | 를 막는다."""
    return s.replace("|", "\\|")


def _tables(spec: list[dict]) -> dict[str, list[dict]]:
    """테이블 이름 → 열 행 목록(CSV 첫 등장 순)."""
    out: dict[str, list[dict]] = {}
    for r in spec:
        out.setdefault(r["테이블"], []).append(r)
    return out


def _fmt_attr(r: dict) -> str:
    """기본키는 밑줄, 외래키는 (FK→참조 테이블)."""
    s = f"<u>{r['속성']}</u>" if r.get("기본키") == "PK" else r["속성"]
    if r.get("외래키"):
        s += f"(FK→{r['외래키'].split('.')[0]})"
    return s


def _step_result(rule: dict, tables: dict[str, list[dict]], weak: set[str] = frozenset()) -> str:
    """규칙 행 하나를 적용한 결과를 한 줄로. spec이 없으면 빈 문자열.

    weak: 약한 개체 릴레이션(규칙 3-2 행이 있는 릴레이션). 규칙 1 단계의 키는 부분키로 적는다.
    """
    cols = tables.get(rule["릴레이션"])
    if not cols:
        return ""
    k = rule["규칙"]
    if k == "1":
        # 규칙 1 단계에서는 개체 자기 속성만 있다(외래키는 규칙 3에서 들어온다)
        own = [c for c in cols if not c["외래키"]]
        mark = "(부분키)" if rule["릴레이션"] in weak else ""
        attrs = [_fmt_attr(c) + (mark if c.get("기본키") == "PK" else "") for c in own]
        return f"{rule['릴레이션']}({', '.join(attrs)})"
    # 규칙 2·3 뒤에는 외래키까지 모두 들어온 모양이다
    return f"{rule['릴레이션']}({', '.join(_fmt_attr(c) for c in cols)})"


def render_rules_md(rules: list[dict], spec: list[dict] | None = None) -> str:
    """변환 규칙 적용 기록. 교재 p55~61처럼 STEP 1) 규칙 1 적용 … STEP 5) 규칙 5 적용.

    spec(05_테이블명세서 행)을 주면 규칙마다 그 단계의 릴레이션 모양을 함께 적는다.
    """
    tables = _tables(spec or [])
    weak = {r["릴레이션"] for r in rules if r["규칙"] == "3-2"}
    lines = [
        "# 3단계 논리적 설계 — 변환 규칙 적용",
        "",
        "`python -m 설계.render`가 `04_변환규칙.csv`와 `05_테이블명세서.csv`로 만든 파일이다. 손으로 고치지 않는다.",
        "",
        "교재 8장 p55~61의 적용 예처럼 규칙 1부터 5까지 번호 순서로 적용한다. "
        "해당 없는 규칙은 \"적용할 필요가 없음\"으로 적는다(p36). "
        "표기: <u>밑줄</u> = 기본키, (FK→테이블) = 외래키.",
        "",
    ]
    for no, title, none_msg in STEPS:
        lines.append(f"## STEP {no}) 규칙 {no} 적용")
        lines.append("")
        lines.append(title)
        lines.append("")
        rows = [r for r in rules if r["규칙"] == no or r["규칙"].startswith(no + "-")]
        if not rows:
            lines.append(none_msg)
            lines.append("")
            continue
        lines.append(f"적용 행 {len(rows)}개.")
        lines.append("")
        lines.append("| 규칙 | 원천 | 릴레이션 | 설명 |")
        lines.append("|---|---|---|---|")
        for r in rows:
            lines.append(f"| {r['규칙']} | {_cell(r['원천'])} | {_cell(r['릴레이션'])} | {_cell(r['설명'])} |")
        lines.append("")
        if tables:
            lines.append("이 STEP 뒤의 릴레이션:")
            lines.append("")
            seen = []
            for r in rows:
                if r["릴레이션"] not in seen:
                    seen.append(r["릴레이션"])
            for t in seen:
                last = [r for r in rows if r["릴레이션"] == t][-1]
                res = _step_result(last, tables, weak)
                if res:
                    lines.append(f"- {res}")
            lines.append("")
    if tables:
        lines.append("## 최종 릴레이션 스키마")
        lines.append("")
        lines.append(f"릴레이션 {len(tables)}개. 그림은 `04_릴레이션스키마.png`(교재 p62 형식). "
                     "타입·널·기본값·제약조건은 `05_테이블명세서.md`.")
        lines.append("")
        for t, cols in tables.items():
            lines.append(f"- {t}({', '.join(_fmt_attr(c) for c in cols)})")
        lines.append("")
    return "\n".join(lines)


def render_table_spec_md(spec: list[dict]) -> str:
    """테이블 명세서. 테이블마다 교재 p63 그림 8-48 형식 표."""
    tables = _tables(spec)
    lines = [
        "# 3단계 논리적 설계 — 테이블 명세서",
        "",
        "`python -m 설계.render`가 `05_테이블명세서.csv`로 만든 파일이다. 손으로 고치지 않는다.",
        "",
        "형식은 교재 8장 p63 그림 8-48이다. 널 허용 여부 Y = NULL 허용, N = NOT NULL. "
        "외래키 칸은 `참조 테이블.참조 속성`이다. 표 아래 `명세서 문장`은 `01_요구사항명세서.md`의 문장 번호다.",
        "",
        f"테이블 {len(tables)}개, 열 {len(spec)}개.",
        "",
    ]
    for t, cols in tables.items():
        lines.append(f"## {t}")
        lines.append("")
        lines.append(f"| 테이블 이름 | {t} |  |  |  |  |  |")
        lines.append("|---|---|---|---|---|---|---|")
        lines.append(SPEC_HEAD)
        for c in cols:
            cells = [c["속성"], c["데이터타입"], c["널허용"], c["기본값"], c["기본키"], c["외래키"], c["제약조건"]]
            lines.append("| " + " | ".join(_cell(x) for x in cells) + " |")
        nums = []
        for c in cols:
            for n in c.get("문장번호", "").split(","):
                n = n.strip()
                if n and n not in nums:
                    nums.append(n)
        lines.append("")
        lines.append(f"명세서 문장: {', '.join(sorted(nums, key=int))}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    rules = read_csv(DESIGN_DIR / "04_변환규칙.csv")
    spec = read_csv(DESIGN_DIR / "05_테이블명세서.csv")
    (DESIGN_DIR / "04_변환규칙적용.md").write_text(render_rules_md(rules, spec), encoding="utf-8")
    (DESIGN_DIR / "05_테이블명세서.md").write_text(render_table_spec_md(spec), encoding="utf-8")
    print("04_변환규칙적용.md, 05_테이블명세서.md를 썼다")


if __name__ == "__main__":
    main()
