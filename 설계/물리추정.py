"""4단계 물리적 설계 추정: 레코드 크기, 레코드 수, 용량, 인덱스 용량.

사용: python -m 설계.물리추정   (3절 표와 인덱스 용량 표를 표준 출력에 쓴다)
"""
import csv
import json
import re
from pathlib import Path

from 설계.검사 import DATA_DIR, DESIGN_DIR, read_csv

MB = 1_048_576
MBR_BYTES = 32  # 공간 인덱스 항목 크기(최소 경계 사각형)

# 가정·시연·수동 입력 상수(원본에서 셀 수 없는 값)
PER_ITEM_ROWS = 3        # 가정: 평가항목마다 필요 과목·장비 3행(06 표에 '가정')
DEMO_USERS = 3           # 시연 상수: 시연사용자1~3 (개발설계 시연 시나리오)
DEMO_FAVORITES = 15      # 시연 상수: 관심병원 15행(출처: 구현계획 Task 5 셈법 표)
BIG5_ROWS = 5            # 수동 입력: 빅5 병원 5곳(P20)
QUALITY_TYPES = {"01", "11"}  # 병원품질점수 대상: 종별코드 01(상급종합)·11(종합병원)

# 셈법 구분(3절 표의 셈법 열)
SRC, APPROX, ASSUME = "원본에서 셈", "정제 전 근사", "가정·시연 상수"
METHOD = {
    "시도": SRC, "시군구": APPROX, "인구": APPROX, "종별": SRC, "병원": SRC,
    "진료과목": SRC, "장비": SRC, "간호등급유형": SRC,
    "병원_진료과목": APPROX, "병원_장비": APPROX, "병원_간호등급": APPROX,
    "평가항목": SRC, "병원_평가": APPROX,
    "평가항목_필요과목": ASSUME, "평가항목_필요장비": ASSUME,
    "상병": SRC, "질병통계": SRC, "질병통계_전국": SRC,
    "사용자": ASSUME, "관심병원": ASSUME, "비교기준병원": ASSUME,
    "병원품질점수": "정제 전 근사(상한)", "품질모델_항목": APPROX,
    # req-v4 장기요양 표(8절)
    "요양기관유형": SRC, "요양기관": SRC, "요양기관_정원": SRC, "요양기관_인력": SRC,
    "요양기관_평가": "정제 전 근사(상한)", "요양평가_영역점수": ASSUME, "관심요양기관": ASSUME,
}

# 장기요양 평가 API 판별 행 수(설계 5.1 ②③, 2026-11-30 조정자가 센 값). 평가 JSON은 아직 저장하지 않아
# 이 단계에서 다시 세지 못했다. Task 26 수집 뒤 실측으로 바꾼다.
LTC_EVAL_ROWS = {"20230926": 20_575, "20231231": 9_083, "20241231": 34_406, "20260625": 27_947,
                 "수시20260917": 1_964}
LTC_MAX_AREAS = 5        # 가정: 영역 점수는 평가마다 최대 5행(2025년 전 5개, 2025년 4개. 설계 5.1)


def type_bytes(t: str) -> int:
    """열 타입 하나의 최대 저장 바이트(utf8mb4 한글 3바이트 가정)."""
    t = t.strip().upper()
    m = re.fullmatch(r"CHAR\((\d+)\)", t)
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"VARCHAR\((\d+)\)", t)
    if m:
        return 3 * int(m.group(1)) + 2
    if t.startswith("ENUM"):
        return 1
    if t == "DECIMAL(9,6)":
        return 5
    if t == "DECIMAL(5,2)":
        return 3        # 정수 3자리 2바이트 + 소수 2자리 1바이트
    fixed = {"INT": 4, "SMALLINT": 2, "TINYINT": 1, "BIGINT": 8, "DOUBLE": 8,
             "DATE": 3, "POINT": 25, "BOOLEAN": 1}
    if t in fixed:
        return fixed[t]
    raise ValueError(f"모르는 타입: {t!r}")


def row_bytes(spec: list[dict]) -> dict[str, int]:
    """테이블별 레코드 최대 크기(열 크기 합)."""
    out: dict[str, int] = {}
    for r in spec:
        out[r["테이블"]] = out.get(r["테이블"], 0) + type_bytes(r["데이터타입"])
    return out


def estimate_table(spec: list[dict], counts: dict[str, int]) -> list[dict]:
    """테이블별 예상 용량. counts에 없는 테이블이 있으면 KeyError."""
    out = []
    for t, size in row_bytes(spec).items():
        n = counts[t]
        out.append({"테이블": t, "예상레코드수": n, "레코드크기_B": size,
                    "예상용량_MB": round(n * size / MB, 1)})
    return out


def _pk_bytes(spec: list[dict], table: str) -> int:
    return sum(type_bytes(r["데이터타입"]) for r in spec
               if r["테이블"] == table and r.get("기본키") == "PK")


def index_mb(spec: list[dict], counts: dict[str, int], table: str,
             cols: list[str], spatial: bool = False) -> float:
    """보조 인덱스 하나의 용량(MB). InnoDB 보조 인덱스는 기본키를 함께 저장한다."""
    size = {r["속성"]: type_bytes(r["데이터타입"]) for r in spec if r["테이블"] == table}
    key = MBR_BYTES if spatial else sum(size[c] for c in cols)
    return round((key + _pk_bytes(spec, table)) * counts[table] / MB, 1)


def fk_indexes(spec: list[dict]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """외래키 열을 (이름 붙인 인덱스가 필요한 것, 기본키 맨 앞 열이라 필요 없는 것)으로 나눈다.
    반환: ([(테이블, 열)…], [(테이블, 열)…]). 외래키 열은 모두 한 열짜리다."""
    first_pk: dict[str, str] = {}
    for r in spec:
        if r["기본키"] == "PK":
            first_pk.setdefault(r["테이블"], r["속성"])
    # 복합 외래키(같은 부모를 가리키는 열이 둘 이상)는 기본키 앞 열들이라 따로 인덱스를 두지 않는다
    parents: dict[tuple[str, str], int] = {}
    for r in spec:
        if r["외래키"]:
            k = (r["테이블"], r["외래키"].split(".")[0])
            parents[k] = parents.get(k, 0) + 1
    named, leading = [], []
    for r in spec:
        if r["외래키"]:
            composite = parents[(r["테이블"], r["외래키"].split(".")[0])] > 1
            (leading if composite or first_pk.get(r["테이블"]) == r["속성"] else named).append(
                (r["테이블"], r["속성"]))
    return named, leading


# ---------- 원본 세기 ----------

def _glob1(folder: Path, prefix: str) -> Path:
    hits = sorted(p for p in folder.glob("*.csv") if p.name.startswith(prefix))
    if len(hits) != 1:
        raise FileNotFoundError(f"{folder} 아래 '{prefix}'로 시작하는 CSV가 {len(hits)}개")
    return hits[0]


def _rows(path: Path, enc: str) -> list[dict]:
    with open(path, encoding=enc, newline="") as f:
        return list(csv.DictReader(f))


def source_counts() -> dict[str, int]:
    """테이블 23개의 예상 레코드 수. 원본에서 센 값 + 가정·시연 상수."""
    base = DATA_DIR / "파일_전국병의원약국현황_20260930"
    hosp = _rows(_glob1(base, "1."), "cp949")
    subj = _rows(_glob1(base, "5."), "cp949")
    equip = _rows(_glob1(base, "7."), "cp949")
    nurse = _rows(_glob1(base, "9."), "cp949")
    dis_dir = DATA_DIR / "빅데이터개방시스템_질병통계"
    dis = _rows(next(dis_dir.glob("*.csv")), "utf-8-sig")
    with open(DATA_DIR / "api_20261103" / "병원평가_전체.json", encoding="utf-8") as f:
        ev = json.load(f)

    def uniq(rows, col):
        return len({r[col] for r in rows if r[col].strip()})

    withxy = [r for r in hosp if r["좌표(X)"].strip() and r["좌표(Y)"].strip()]
    items = {k for r in ev for k in r if re.fullmatch(r"asmGrd\d\d", k)}
    cells = sum(1 for r in ev for k in items
                if r.get(k) is not None and str(r[k]).strip() != "")
    n_sgg = uniq(hosp, "시군구코드")
    c = {
        "시도": uniq(hosp, "시도코드"),
        "시군구": n_sgg,
        "인구": n_sgg,  # 통계연월 1개
        "종별": uniq(hosp, "종별코드"),
        "병원": len(withxy),
        "진료과목": uniq(subj, "진료과목코드"),
        "장비": uniq(equip, "장비코드"),
        "간호등급유형": uniq(nurse, "유형코드"),
        "병원_진료과목": len(subj),
        "병원_장비": len(equip),
        "병원_간호등급": len(nurse),
        "평가항목": len(items),
        "병원_평가": cells,
        "상병": uniq(dis, "상병코드"),
        "질병통계": sum(1 for r in dis if r["요양기관소재지"] != "계"),
        "질병통계_전국": sum(1 for r in dis if r["요양기관소재지"] == "계"),
        "사용자": DEMO_USERS,
        "관심병원": DEMO_FAVORITES,
        "비교기준병원": BIG5_ROWS,
        "병원품질점수": sum(1 for r in withxy if r["종별코드"].strip() in QUALITY_TYPES),
    }
    c.update(ltc_counts())
    c["평가항목_필요과목"] = c["평가항목"] * PER_ITEM_ROWS
    c["평가항목_필요장비"] = c["평가항목"] * PER_ITEM_ROWS
    c["품질모델_항목"] = c["평가항목"]  # 상한
    return c


def ltc_counts() -> dict[str, int]:
    """장기요양 표 7개의 예상 레코드 수. 엑셀은 읽어서 세고, 평가 API 행 수는 LTC_EVAL_ROWS(설계 5.1)다."""
    from 설계.원천확인 import LTC_XLSX_COPY, LTC_XLSX_NAME, read_xlsx
    path = LTC_XLSX_COPY if LTC_XLSX_COPY.exists() else DATA_DIR.parent / LTC_XLSX_NAME
    s = read_xlsx(path)
    cap = s["입소인원"]
    evals = sum(LTC_EVAL_ROWS.values())
    return {
        "요양기관유형": len(set(cap["기관유형코드"]) | set(s["인력현황"]["기관유형코드"])),
        "요양기관": len(s["일반현황"]),
        "요양기관_정원": int((cap["정원"] != "").sum()),     # 정원이 빈 행은 적재하지 않는다
        "요양기관_인력": len(s["인력현황"]),
        "요양기관_평가": evals,                               # 판 합(겹침·기관 불일치 제거 전 상한)
        "요양평가_영역점수": evals * LTC_MAX_AREAS,
        "관심요양기관": DEMO_FAVORITES,
    }


# 추가 인덱스(Task 11 03_인덱스.sql): (이름, 테이블, 열, 공간)
EXTRA_INDEXES = [
    ("ix_평가_항목등급", "병원_평가", ["항목코드", "결과구분", "등급"], False),
    ("sx_병원_위치", "병원", ["위치"], True),
]


def main() -> None:
    spec = read_csv(DESIGN_DIR / "05_테이블명세서.csv")
    counts = source_counts()
    est = estimate_table(spec, counts)
    print("| 테이블 | 예상 레코드 수 | 레코드 크기(B, 최대) | 예상 용량(MB) | 셈법 | 실측 |")
    print("|---|---:|---:|---:|---|---|")
    for e in est:
        print(f"| {e['테이블']} | {e['예상레코드수']:,} | {e['레코드크기_B']:,} | "
              f"{e['예상용량_MB']:,.1f} | {METHOD[e['테이블']]} | |")
    total = round(sum(e["예상용량_MB"] for e in est), 1)
    print(f"| 합계 | | | {total:,.1f} | | |")
    print()
    named, _ = fk_indexes(spec)
    print("| 인덱스 | 테이블 | 열 | 종류 | 예상 용량(MB) |")
    print("|---|---|---|---|---:|")
    idx_total = 0.0
    for t, col in named:
        v = index_mb(spec, counts, t, [col])
        idx_total += v
        print(f"| fk_{t}_{col} | {t} | {col} | 외래키 | {v:,.1f} |")
    for name, t, cols, sp in EXTRA_INDEXES:
        v = index_mb(spec, counts, t, cols, spatial=sp)
        idx_total += v
        print(f"| {name} | {t} | {', '.join(cols)} | {'SPATIAL' if sp else '추가'} | {v:,.1f} |")
    print(f"| 합계 | | | | {idx_total:,.1f} |")


if __name__ == "__main__":
    main()
