"""Chen 표기 E-R 다이어그램을 그린다(교재 4장 p14~42, 8장 p32).

개체 사각형, 약한 개체 이중 사각형, 속성 타원, 키 속성 밑줄, 유도 속성 점선 타원,
관계 마름모, 식별 관계 이중 마름모, 대응 수 1·n·m, 필수 참여 이중선.

사용: python -m 설계.draw_chen
"""
import graphviz

from 설계.검사 import DESIGN_DIR, read_csv

FONT = "Apple SD Gothic Neo"

# 스펙 7절 영역
AREAS: dict[str, set[str]] = {
    "지역": {"시도", "시군구", "인구"},
    "병원": {"종별", "병원", "진료과목", "장비", "간호등급유형"},
    "평가질병": {"평가항목", "상병", "질병통계", "질병통계_전국"},
    "사용자": {"사용자", "비교기준병원"},
    "분석": {"병원품질점수", "품질모델_항목"},
    "장기요양": {"요양기관", "요양기관유형", "요양기관_평가", "요양평가_영역점수"},
}

# 대응 수 → (개체1 쪽 라벨, 개체2 쪽 라벨)
CARD_LABELS = {"1:1": ("1", "1"), "1:n": ("1", "n"), "n:m": ("n", "m")}


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_chen(entities: list[dict], relations: list[dict],
               only: set[str] | None = None, attrs: str = "all") -> graphviz.Graph:
    """개체속성·관계 행으로 Chen 다이어그램을 만든다.

    only: 속성까지 그릴 개체 집합(None이면 모든 개체). only 밖 개체는 only 안 개체와
    관계로 이어질 때만 이름만 있는 사각형으로 그린다. attrs: "all" 또는 "key".
    """
    if attrs not in ("all", "key"):
        raise ValueError(f"attrs는 'all' 또는 'key': {attrs!r}")

    names = [r["소속"] for r in entities if r.get("분류") == "개체"]
    full = set(names) if only is None else set(only)
    # 규약: 약한개체관계 = Y인 관계는 개체1이 강한 개체(1쪽), 개체2가 약한 개체(n쪽)다(검사기 C4·C5와 같다)
    weak = {r["개체2"] for r in relations if r.get("약한개체관계") == "Y"}

    # 그릴 관계: 한쪽 이상이 full 안
    rels = [r for r in relations if r["개체1"] in full or r["개체2"] in full]
    outside = {e for r in rels for e in (r["개체1"], r["개체2"]) if e not in full}

    g = graphviz.Graph("ERD")
    g.attr(fontname=FONT)
    g.attr("node", fontname=FONT)
    g.attr("edge", fontname=FONT)

    # 개체
    for e in names:
        if e in full:
            if e in weak:
                g.node(e, label=e, shape="box", peripheries="2")
            else:
                g.node(e, label=e, shape="box")
        elif e in outside:
            g.node(e, label=e, shape="box")

    # 개체 속성
    for r in entities:
        k, e = r.get("분류"), r.get("소속")
        if k not in ("속성", "키속성") or e not in full:
            continue
        if attrs == "key" and k != "키속성":
            continue
        a = r["속성명"]
        if k == "키속성":
            label = f"<<U>{_esc(a)}</U>" + ("<BR/>(부분키)>" if e in weak else ">")
        else:
            label = a
        opts = {"shape": "ellipse"}
        if r.get("비고", "") == "유도":
            opts["style"] = "dashed"
        nid = f"{e}.{a}"
        g.node(nid, label=label, **opts)
        g.edge(nid, e)

    # 관계
    for r in rels:
        rid = f"관계.{r['관계명']}"
        if r.get("약한개체관계") == "Y":
            g.node(rid, label=r["관계명"], shape="diamond", peripheries="2")
        else:
            g.node(rid, label=r["관계명"], shape="diamond")
        l1, l2 = CARD_LABELS[r["대응수"]]
        for ent, lab, part in ((r["개체1"], l1, r["개체1참여"]), (r["개체2"], l2, r["개체2참여"])):
            opts = {"label": lab}
            if part == "필수":
                opts["color"] = "black:white:black"
            g.edge(rid, ent, **opts)
        if attrs == "all":
            for a in [x.strip() for x in r.get("관계속성", "").split(";") if x.strip()]:
                aid = f"{rid}.{a}"
                g.node(aid, label=a, shape="ellipse")
                g.edge(aid, rid)
    return g


def _save(g: graphviz.Graph, stem: str, svg: bool = False) -> None:
    (DESIGN_DIR / f"{stem}.png").write_bytes(g.pipe(format="png"))
    if svg:
        (DESIGN_DIR / f"{stem}.svg").write_bytes(g.pipe(format="svg"))
    print(f"저장: {stem}")


# neato 시작 배치 씨앗. 0~24를 돌려 간선 교차(직선 기준)와 간선 라벨 겹침(노드 외곽 상자 기준)의
# 합이 가장 작은 값을 골랐다. 그 뒤 PNG를 눈으로 확인했다.
SEEDS = {"전체": "3", "지역": "0", "병원": "12", "평가질병": "1", "사용자": "0", "분석": "0", "장기요양": "0"}


def _layout(g: graphviz.Graph, seed: str) -> None:
    # neato: 마름모 주위로 속성·개체가 퍼지는 Chen 그림에 dot(계층 배치)보다 맞다
    g.attr(layout="neato", overlap="false", sep="+12", splines="true", start=seed, dpi="150")


def main() -> None:
    ents = read_csv(DESIGN_DIR / "02_개체속성.csv")
    rels = read_csv(DESIGN_DIR / "02_관계.csv")

    # 위 규약 확인: 식별 관계의 개체2는 개체속성 비고가 '약한 개체'로 시작해야 한다
    weak_note = {r["소속"] for r in ents if r["분류"] == "개체" and r["비고"].startswith("약한 개체")}
    for r in rels:
        if r["약한개체관계"] == "Y":
            assert r["개체2"] in weak_note, f"식별 관계 '{r['관계명']}'의 개체2 '{r['개체2']}'가 약한 개체가 아님"

    g = build_chen(ents, rels, attrs="key")
    _layout(g, SEEDS["전체"])
    _save(g, "03_ERD_전체", svg=True)

    for area, members in AREAS.items():
        g = build_chen(ents, rels, only=members, attrs="all")
        _layout(g, SEEDS[area])
        _save(g, f"03_ERD_{area}")


if __name__ == "__main__":
    main()
