"""시험용 장기요양 fixture를 만든다(표준 라이브러리만 사용): 장기요양_소규모.xlsx, 장기요양_평가_소규모.json.

기관·평가 행은 모두 시험용 예시이며 실제 기관과 무관하다. 열 이름은 실제 파일·API와 같다.
사용: python tests/fixtures/make_장기요양_xlsx.py
"""
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent


def col(n: int) -> str:
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def sheet_xml(rows):
    out = ['<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for i, row in enumerate(rows, 1):
        out.append(f'<row r="{i}">')
        for j, v in enumerate(row):
            if v == "":
                continue
            out.append(f'<c r="{col(j)}{i}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>')
        out.append("</row>")
    out.append("</sheetData></worksheet>")
    return "".join(out)


def write_xlsx(path, sheets):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/></Types>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
                   + "</Relationships>")
        for i, rows in enumerate(sheets.values(), 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml(rows))


GEN = ["장기요양기관코드", "장기요양기관이름", "우편번호", "시도코드", "시군구코드", "법정동코드",
       "시도 시군구 법정동명", "지정일자", "설치신고일자", "기관별 상세주소"]
STAFF = ["시설장", "사무국장", "사회복지사", "의사_전임", "의사_촉탁", "간호사", "간호조무사", "치위생사",
         "물리치료사", "작업치료사", "요양보호사", "영양사", "기타"]

# (기관코드, 이름, 우편번호, 시도, 시군구, 법정동명 열, 상세주소)
INST = [
    ("11111000001", "시험요양원1", "03001", "11", "110", "서울특별시 종로구 가동", "서울특별시 종로구 시험길 1"),
    ("11111000002", "시험공동생활가정2", "03002", "11", "110", "서울특별시 종로구 나동", "서울특별시 종로구 시험길 2"),
    ("11111000003", "시험요양원3", "123456", "11", "110", "서울특별시 종로구 다동", "서울특별시 종로구 시험길 3"),
    ("13117000001", "시험요양원4", "44001", "31", "170", "울산광역시 동구 라동", "울산광역시 동구 시험길 4"),
    ("31111000009", "시험재가센터5", "03005", "11", "110", "서울특별시 종로구 마동", "서울특별시 종로구 시험길 5"),
    ("11111000010", "시험요양원6", "03006", "11", "999", "서울특별시 가상구 바동", "서울특별시 가상구 시험길 6"),
]
# (기관코드, 유형, 정원, 요양보호사, 간호사, 간호조무사)
CAP = [
    ("11111000001", "A03", 40, 20, 1, 1), ("11111000002", "A04", 9, 3, 0, 0),
    ("11111000003", "A03", 30, 10, 2, 0), ("13117000001", "A03", 50, 25, 3, 2),
    ("31111000009", "C01", 0, 5, 0, 0), ("11111000010", "A03", 20, 10, 1, 0),
    ("11111000001", "G31", 12, 0, 0, 0),
]
TYPE_NAME = {"A03": "노인요양시설(개정법)", "A04": "노인요양공동생활가정", "C01": "재가장기요양기관 방문요양",
             "G31": "치매전담실가형1실"}


def build_xlsx(path):
    gen = [GEN] + [[c, n, z, s, g, "100", d, "20200101", "20191201", a] for c, n, z, s, g, d, a in INST]
    cap = [["장기요양기관코드", "기관유형코드", "기관유형명", "정원"]] + \
          [[c, t, TYPE_NAME[t], str(q)] for c, t, q, *_ in CAP]
    staff = [["장기요양기관코드", "기관유형코드", "기관유형코드명"] + STAFF]
    for c, t, q, yb, ns, nj in CAP:
        v = {k: "0" for k in STAFF}
        v["요양보호사"], v["간호사"], v["간호조무사"] = str(yb), str(ns), str(nj)
        staff.append([c, t, TYPE_NAME[t]] + [v[k] for k in STAFF])
    define = [["코드", "이름"], ["A03", "노인요양시설(개정법)"], ["A04", "노인요양공동생활가정"],
              ["C01", "재가장기요양기관 방문요양"], ["G31", "치매전담실 가형 1실"], ["︙", "︙"]]
    write_xlsx(path, {"일반현황": gen, "입소인원": cap, "인력현황": staff, "기관유형코드 정의": define})


AREAS5 = ["기관운영", "수급자권리보장", "환경및안전", "급여제공과정", "급여제공결과"]
AREAS25 = ["기관운영(2025)", "수급자존중(2025)", "서비스제공(2025)", "서비스결과(2025)"]


def std_row(기호, 이름, 구분, 급여, 등급, 총점, 일자, areas=None, new=False, shape="표준"):
    """API 원본 모양의 행. new=True면 2025년 영역 4열만 값이 있고 옛 5열은 None."""
    r = {"연번": 1, "장기요양기관기호": 기호, "장기요양기관명": 이름, "평가구분": 구분, "급여종류": 급여,
         "관할시도명": "시험", "관할시군구명": "시험", "평가일자": 일자}
    vals = {}
    if new:
        for a in AREAS5:
            vals[a] = None
        for i, a in enumerate(AREAS25):
            vals[a] = f"{80 + i}.00"
    else:
        for i, a in enumerate(AREAS5):
            vals[a] = f"{70 + i}.50"
    if shape == "표준":
        r.update({"설립주체": "법인", "평가등급": 등급, "평가총점": 총점})
    else:  # 20231231 판 모양
        r.pop("연번")
        r.update({"NO": 1, "기관설립주체": "개인", "최종등급": 등급, "평가점수": 총점})
    r.update(vals)
    return r


def build_json(path):
    ed = {
        "20230926": [
            std_row("1-11110-00001", "시험요양원1", "2021년 정기평가", "01.입소시설30인이상", "A", "95.10", "2021-11-02"),
            std_row("1-11110-00002", "시험공동생활가정2", "2021년 정기평가", "03.입소시설10인미만", "A", None, "2021-10-05"),
            std_row("1-31170-00001", "시험요양원4", "2021년 정기평가", "01.입소시설30인이상", "C", "65.00", "2021-09-01"),
        ],
        "20231231": [
            std_row("1-11110-00002", "시험공동생활가정2", "2024년 정기평가", "04.방문요양", "A", "93.05", "2024-02-19", shape="옛"),
        ],
        "20241231": [  # 옛 판에 L1 2025를 다른 등급으로 둔 행(시험용). 최신 판 값이 이겨야 한다.
            std_row("1-11110-00001", "시험요양원1", "2025년 정기평가", "01.입소시설30인이상", "C", "60.00", "2025-06-01"),
        ],
        "20260625": [
            std_row("1-11110-00001", "시험요양원1", "2025년 정기평가", "01.입소시설30인이상", "A", "96.00", "2025-07-01", new=True),
            std_row("1-11110-00002", "시험공동생활가정2", "2025년 정기평가", "03.입소시설10인미만", "B", "82.00", "2025-07-02", new=True),
            std_row("1-11110-00010", "시험요양원6", "2025년 정기평가", "01.입소시설30인이상", "A", "90.00", "2025-08-01", new=True),
            std_row("1-99999-00001", "없는기관", "2025년 정기평가", "01.입소시설30인이상", "A", "91.00", "2025-08-02", new=True),
        ],
        "20260917": [
            std_row("1-31170-00001", "시험요양원4", "2023년 수시평가", "01.입소시설30인이상", "B", "75.00", "2023-12-08"),
        ],
    }
    path.write_text(json.dumps(ed, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    build_xlsx(HERE / "장기요양_소규모.xlsx")
    build_json(HERE / "장기요양_평가_소규모.json")
    print("만들었다")
