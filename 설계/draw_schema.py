"""릴레이션 스키마 그림을 그린다(교재 8장 p62 형식).

릴레이션마다 한 줄. 이름 뒤에 속성 칸이 가로로 이어진다. 기본키는 밑줄, 외래키 칸은 음영이다.
외래키 칸 아래에 참조 테이블 이름을 작게 적는다(교재의 "외래키" 화살표 대신. 화살표 26개는 겹친다).
교재 p62는 n측으로 옮긴 관계 속성도 음영으로 칠한다. 이 설계의 1:n 관계에는 관계 속성이 없어 외래키만 칠한다.

사용: python -m 설계.draw_schema
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle
from matplotlib.textpath import TextPath

from 설계.검사 import DESIGN_DIR, read_csv

plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False

FONT_SIZE = 10          # 속성 글자 크기(pt)
NAME_SIZE = 11          # 테이블 이름 글자 크기(pt)
REF_SIZE = 7            # 참조 테이블 글자 크기(pt)
PAD = 7                 # 칸 안 좌우 여백(pt)
CELL_H = 22             # 칸 높이(pt)
ROW_GAP = 16            # 줄 사이(참조 글자 자리, pt)
NAME_W = 118            # 테이블 이름 자리 너비(pt)
MARGIN = 20             # 그림 가장자리(pt)
FK_FILL = "#c9c9c9"     # 외래키 음영


def schema_rows(spec: list[dict]) -> list[tuple[str, list[tuple[str, bool, bool]]]]:
    """(테이블, [(속성, PK인가, FK인가)]). 테이블과 속성 순서는 CSV 첫 등장 순."""
    out: dict[str, list[tuple[str, bool, bool]]] = {}
    for r in spec:
        out.setdefault(r["테이블"], []).append((r["속성"], r["기본키"] == "PK", bool(r["외래키"])))
    return list(out.items())


def _text_w(s: str, size: float) -> float:
    """글자 너비(pt). AppleGothic에는 굵은 글꼴이 없어 보통 굵기만 쓴다."""
    prop = FontProperties(family="AppleGothic", size=size)
    return TextPath((0, 0), s, prop=prop).get_extents().width


def draw(spec: list[dict]):
    rows = schema_rows(spec)
    refs = {(r["테이블"], r["속성"]): r["외래키"].split(".")[0] for r in spec if r["외래키"]}

    # 칸 너비: 속성 글자와 참조 글자 중 넓은 쪽
    def cell_w(t, a):
        w = _text_w(a, FONT_SIZE)
        if (t, a) in refs:
            w = max(w, _text_w("→" + refs[(t, a)], REF_SIZE))
        return w + 2 * PAD

    widths = [NAME_W + sum(cell_w(t, a) for a, _, _ in attrs) for t, attrs in rows]
    legend_h = 30
    W = max(widths) + 2 * MARGIN
    H = len(rows) * (CELL_H + ROW_GAP) + 2 * MARGIN + legend_h

    fig = plt.figure(figsize=(W / 72, H / 72), dpi=200)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)       # 위에서 아래로
    ax.axis("off")

    # 범례
    y0 = MARGIN
    ax.add_patch(Rectangle((MARGIN, y0), 26, 14, facecolor="white", edgecolor="black", lw=0.8))
    ax.text(MARGIN + 13, y0 + 7, "키", ha="center", va="center", fontsize=8)
    ax.plot([MARGIN + 6, MARGIN + 20], [y0 + 12, y0 + 12], color="black", lw=0.8)
    ax.text(MARGIN + 32, y0 + 7, "기본키(밑줄)", va="center", fontsize=8)
    lx = MARGIN + 110
    ax.add_patch(Rectangle((lx, y0), 26, 14, facecolor=FK_FILL, edgecolor="black", lw=0.8))
    ax.text(lx + 32, y0 + 7, "외래키(음영). 칸 아래 →참조 테이블", va="center", fontsize=8)

    y = MARGIN + legend_h
    for t, attrs in rows:
        ax.text(MARGIN, y + CELL_H / 2, t, va="center", ha="left", fontsize=NAME_SIZE)
        x = MARGIN + NAME_W
        for a, pk, fk in attrs:
            w = cell_w(t, a)
            ax.add_patch(Rectangle((x, y), w, CELL_H, facecolor=FK_FILL if fk else "white",
                                   edgecolor="black", lw=0.8))
            cx = x + w / 2
            ax.text(cx, y + CELL_H / 2, a, ha="center", va="center", fontsize=FONT_SIZE)
            if pk:
                tw = _text_w(a, FONT_SIZE)
                ax.plot([cx - tw / 2, cx + tw / 2], [y + CELL_H - 4, y + CELL_H - 4], color="black", lw=0.9)
            if fk:
                ax.text(cx, y + CELL_H + 2, "→" + refs[(t, a)], ha="center", va="top",
                        fontsize=REF_SIZE, color="#444444")
            x += w
        y += CELL_H + ROW_GAP
    return fig


def main() -> None:
    spec = read_csv(DESIGN_DIR / "05_테이블명세서.csv")
    fig = draw(spec)
    out = DESIGN_DIR / "04_릴레이션스키마.png"
    fig.savefig(out, dpi=200, facecolor="white")
    plt.close(fig)
    print(f"{out.name}를 그렸다(릴레이션 {len(schema_rows(spec))}개)")


if __name__ == "__main__":
    main()
