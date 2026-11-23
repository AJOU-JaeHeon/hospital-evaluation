"""적재 전에 원본 값을 정리하는 순수 함수 모음. DB 접근은 없다."""
import math
from typing import Mapping

import pandas as pd

__all__ = [
    "BED_COLUMNS", "SIDO_SHORT", "parse_grade", "total_beds", "unify_sggu_code",
    "assign_sido", "hira_sggu_key", "mois_sido_code", "mois_sggu_key",
    "drop_parent_cities",
]

# 입원 병상으로 세는 열 11개. 수술실·응급실·분만실·물리치료실 병상은 뺀다.
BED_COLUMNS = ["일반입원실상급병상수", "일반입원실일반병상수", "성인중환자병상수",
               "소아중환자병상수", "신생아중환자병상수", "정신과폐쇄상급병상수",
               "정신과폐쇄일반병상수", "정신과개방상급병상수", "정신과개방일반병상수",
               "격리병실병상수", "무균치료실병상수"]

# 시도코드 → 짧은 이름. 출처: sql/02_코드입력.sql의 시도 17개(구현계획 Task 7 값 목록).
SIDO_SHORT = {
    "110000": "서울", "210000": "부산", "220000": "인천", "230000": "대구", "240000": "광주",
    "250000": "대전", "260000": "울산", "310000": "경기", "320000": "강원", "330000": "충북",
    "340000": "충남", "350000": "전북", "360000": "전남", "370000": "경북", "380000": "경남",
    "390000": "제주", "410000": "세종",
}

# 행안부 시도명 → 시도코드. 출처: 구현계획 Task 8 값 목록.
_MOIS_SIDO = {
    "서울특별시": "110000", "부산광역시": "210000", "인천광역시": "220000",
    "대구광역시": "230000", "광주광역시": "240000", "대전광역시": "250000",
    "울산광역시": "260000", "경기도": "310000", "강원특별자치도": "320000",
    "강원도": "320000", "충청북도": "330000", "충청남도": "340000",
    "전북특별자치도": "350000", "전라북도": "350000", "전라남도": "360000",
    "경상북도": "370000", "경상남도": "380000", "제주특별자치도": "390000",
    "세종특별자치시": "410000",
}
_GWANGJU_DISTRICTS = {"동구", "서구", "남구", "북구", "광산구"}
_METRO = {"부산", "대구", "인천", "광주", "대전", "울산"}


def _blank(v: object) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (isinstance(v, str) and v.strip() == "")


def parse_grade(raw: object):
    """등급 원값을 (결과구분, 등급)으로 바꾼다. 알 수 없는 값은 None."""
    if isinstance(raw, bool) or _blank(raw):
        return None
    if isinstance(raw, str):
        s = raw.strip()
        if s in ("등급제외", "양호"):
            return (s, None)
        try:
            v = float(s)
        except ValueError:
            return None
    elif isinstance(raw, (int, float)):
        v = float(raw)
    else:
        return None
    if not math.isfinite(v) or v != int(v) or not 1 <= int(v) <= 5:
        return None
    return ("등급", int(v))


def total_beds(row: Mapping[str, object]) -> int:
    """BED_COLUMNS 값을 정수로 더한다. 결측·빈칸은 0.

    숫자가 아닌 문자열('abc', 'nan')은 ValueError를 낸다. Task 9는 이 오류를 기대한다.
    병원 시설정보 CSV 105,749행의 11개 병상 열은 모두 숫자이고 빈칸이 없다(직접 센 값).
    """
    total = 0
    for c in BED_COLUMNS:
        v = row.get(c)
        if _blank(v):
            continue
        total += int(float(v))
    return total


def unify_sggu_code(sggu_code: str) -> str:
    """옛 광주 시군구코드 2개를 전남광주 코드로 맞춘다."""
    return {"240001": "360801", "240002": "360802"}.get(sggu_code, sggu_code)


def assign_sido(sido_code: str, sggu_code: str) -> str:
    """통일한 시군구코드가 3608로 시작하면 광주(240000), 아니면 원래 시도."""
    if sido_code == "240000" or unify_sggu_code(sggu_code).startswith("3608"):
        return "240000"
    return sido_code


def hira_sggu_key(sido_short: str, sggu_name: str) -> str:
    """심평원 시군구 이름을 행안부와 맞출 열쇠로 바꾼다.

    주의: CSV의 세종 시도코드명은 '세종시'지만 sido_short에는 SIDO_SHORT의 '세종'을 넣는다.
    이름이 아니라 시도코드로 SIDO_SHORT를 찾아 넘긴다.
    """
    name = "".join(sggu_name.split())
    if sido_short == "세종":
        return "세종"
    # 광역시 구 이름 앞의 시도 이름을 뗀다. 부산진구는 이름 자체이므로 그대로.
    if sido_short in _METRO and name.startswith(sido_short) and name != "부산진구":
        return name[len(sido_short):]
    return name


def mois_sido_code(ctpv_name: str, sgg_name: str) -> str:
    """행안부 시도명을 시도코드로 바꾼다. 통합 광주는 구 이름으로 가른다."""
    if ctpv_name in _MOIS_SIDO:
        return _MOIS_SIDO[ctpv_name]
    if "광주" in ctpv_name:
        first = (sgg_name or "").split()[0] if (sgg_name or "").split() else ""
        return "240000" if first in _GWANGJU_DISTRICTS else "360000"
    raise KeyError(f"알 수 없는 시도명: {ctpv_name}")


def mois_sggu_key(sgg_name: str) -> str:
    """행안부 시군구 이름을 열쇠로 바꾼다. 빈 값은 세종."""
    tokens = (sgg_name or "").split()
    if not tokens:
        return "세종"
    if len(tokens) == 1:
        return tokens[0]
    first = tokens[0][:-1] if tokens[0].endswith("시") else tokens[0]
    return first + "".join(tokens[1:])


def drop_parent_cities(df: pd.DataFrame) -> pd.DataFrame:
    """같은 시도에 '<이름> '으로 시작하는 행이 있으면 그 상위 시 행을 뺀다."""
    names = df.groupby("ctpvNm")["sggNm"].apply(list).to_dict()
    keep = [not any(o.startswith(n + " ") for o in names[c])
            for c, n in zip(df["ctpvNm"], df["sggNm"])]
    return df[keep]
