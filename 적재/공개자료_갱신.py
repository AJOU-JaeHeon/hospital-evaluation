"""공식 연락망과 보유 외래 CSV를 웹에서 쓰는 작은 공개 자료로 변환한다."""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from db import ROOT, connect, query
from 적재.장기요양_적재 import read_xlsx


PUBLIC = ROOT / "앱" / "공개자료"

# 시 소속 일반구만 상위 시의 연락처로 연결한다. 자치구는 각각 직접 대응한다.
CITY_DISTRICTS = {
    "경기": ("고양", "부천", "성남", "수원", "안산", "안양", "용인", "화성"),
    "경남": ("창원",),
    "경북": ("포항",),
    "전북": ("전주",),
    "충남": ("천안",),
    "충북": ("청주",),
}
PROVINCES = dict(zip(
    ("서울특별시", "부산광역시", "대구광역시", "인천광역시", "광주광역시", "대전광역시", "울산광역시",
     "세종특별자치시", "경기도", "강원특별자치도", "충청북도", "충청남도", "전북특별자치도", "전라남도",
     "경상북도", "경상남도", "제주특별자치도"),
    ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북",
     "전남", "경북", "경남", "제주"),
))


def district_key(province, name):
    compact = "".join(name.split())
    if province == "제주":
        compact = compact.removeprefix(province)
    return compact if compact.startswith(province) else province + compact


def read_contacts(path, districts):
    offices = {}
    for sheet, rows in read_xlsx(path).items():
        if sheet not in set(PROVINCES.values()) | {"광주전남"}:
            raise ValueError(f"확인하지 않은 시트 이름입니다. {sheet}")
        for row in rows[2:]:
            # 번호가 매겨진 시군구의 첫 전담 부서만 가져온다. 추가 번호는 공식 원문에서 확인한다.
            if not row[0].strip().isdigit():
                continue
            _, place, department, phone, *_ = row
            place = " ".join(place.split())
            province = place[:2] if sheet == "광주전남" else sheet
            digits = re.sub(r"[\s-]", "", phone)
            parts = re.fullmatch(r"(02|0[3-6][1-5])(\d{3,4})(\d{4})", digits)
            key = district_key(province, place)
            if not parts or key in offices or not place or not department.strip():
                raise ValueError(f"공식 조직명·전화 확인이 필요합니다. {sheet} {place}")
            label = f"{province} {place}" if sheet in {"경기", "부산"} else place
            offices[key] = [label, " ".join(department.split()), "-".join(parts.groups()), []]
    unmatched = []
    for row in districts:
        province, name = row["시도명"], row["시군구명"]
        key = district_key(province, name)
        if key not in offices and name.endswith("구"):
            for city in CITY_DISTRICTS.get(province, ()):
                if name.startswith(city):
                    key = district_key(province, city + "시")
                    break
        if key in offices:
            offices[key][3].append(row["시군구코드"])
        else:
            unmatched.append(f"{province} {name}")
    if unmatched or any(not office[3] for office in offices.values()):
        unlinked = [office[0] for office in offices.values() if not office[3]]
        raise ValueError(f"DB 대응을 확인해 주세요. 지역 {unmatched}, 연락망 {unlinked}")
    return [
        [label, dept, phone, sorted(codes)]
        for label, dept, phone, codes in sorted(offices.values())
    ]


def read_outpatient_flow(path):
    flows = defaultdict(lambda: [0, 0, 0])
    keys = set()
    with path.open(encoding="cp949", newline="") as raw:
        for row in csv.DictReader(raw):
            if row["기관종별"] != "상급종합병원" or row["시도"] == "기타(값없음)":
                continue
            province = PROVINCES[row["시도"]]
            destination = PROVINCES[row["요양기관소속시도"]]
            year = int(row["진료개시년도"])
            key = year, province, destination
            if key in keys:
                raise ValueError(f"중복 진료건수 집계를 확인해 주세요. {key}")
            keys.add(key)
            groups = [flows[province, year]]
            if province != "서울":
                groups.append(flows["서울 외 전국", year])
            count = row["진료건수"].strip()
            for stats in groups:
                if count == "*":
                    if destination == "서울":
                        raise ValueError(f"서울 이용 건수가 비공개입니다. {key}")
                    stats[2] += 1
                else:
                    value = int(count)
                    if value < 0:
                        raise ValueError(f"진료건수가 음수입니다. {key}")
                    stats[0] += value
                    if destination == "서울":
                        stats[1] += value
    return [[name, year, *counts] for (name, year), counts in sorted(flows.items())]


def write_table(filename, records):
    PUBLIC.mkdir(exist_ok=True)
    content = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in records)
    (PUBLIC / filename).write_text("[\n" + content + "\n]\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contacts", type=Path, help="복지부 2026년 11월 원본 XLSX")
    parser.add_argument("--outpatient", type=Path, help="건보공단 외래진료건수 2020~2024 원본 CSV")
    args = parser.parse_args()
    if not (args.contacts or args.outpatient):
        parser.error("변환할 공개 원본을 지정해 주세요.")
    if args.contacts:
        with connect() as conn:
            districts = query(conn, """SELECT 시군구코드, 시도명, 시군구명
                                       FROM 시군구 JOIN 시도 USING (시도코드)""")
        data = read_contacts(args.contacts, districts)
        write_table("통합돌봄_2026-11.json", data)
        print(f"전담 부서 {len(data)}곳, 검색 지역 {sum(len(row[3]) for row in data)}곳")
    if args.outpatient:
        data = read_outpatient_flow(args.outpatient)
        write_table("서울상급종합_외래_2020-2024.json", data)
        print(f"외래 이용 지역·연도 {len(data)}건")


if __name__ == "__main__":
    main()
