"""공식 공개 자료에서 만든 지역별 연락처와 외래 이용 건수."""
import json
from functools import cache
from pathlib import Path

DATA = Path(__file__).with_name("공개자료")
CONTACT_SOURCE = "https://www.mohw.go.kr/board.es?act=view&bid=0071&list_no=1492623&mid=a60302000000"
OUTPATIENT_SOURCE = "https://www.data.go.kr/data/15157577/fileData.do"


@cache
def care_contacts():
    rows = json.loads((DATA / "통합돌봄_2026-11.json").read_text(encoding="utf-8"))
    return {code: {"관할": name, "부서": department, "전화": phone}
            for name, department, phone, codes in rows for code in codes}


def care_contact(code):
    return {"담당": care_contacts().get(code), "기준": "2026년 11월", "출처": CONTACT_SOURCE}


@cache
def outpatient_flow():
    rows = json.loads((DATA / "서울상급종합_외래_2020-2024.json").read_text(encoding="utf-8"))
    result = {}
    for name, year, total, seoul, hidden in rows:
        result.setdefault(name, []).append({"연도": year, "전국": total, "서울": seoul, "비공개행": hidden})
    return {"지역": result, "출처": OUTPATIENT_SOURCE}
