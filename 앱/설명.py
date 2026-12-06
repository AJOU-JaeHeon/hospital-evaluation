"""화면 3의 병원 설명과 화면 8의 요양원 설명. LLM이 쓴 문장의 숫자를 DB 근거와 자동으로 맞춰 보고, 하나라도 근거에 없으면 버린다.
근거는 hospital_detail이 이미 가져온 값(축소점수·규모예측·잔차·기여 등)을 그대로 쓴다. 다시 계산하지 않는다."""
import json
import re

from 앱.llm import Failure, LLMUnavailable, ask_json
from 앱.질의 import hospital_detail, list_items, ltc_detail, ltc_supply, ltc_supply_median

UNAVAILABLE = Failure.UNKNOWN.value
INVENTED = "근거에 없는 숫자"
GRADE_MIX = "요양원 등급(A~E)에 요양병원 등급(1~5)이 섞였습니다"

EXPLAIN_SCHEMA = {
    "type": "object",
    "required": ["문장"],
    "properties": {"문장": {"type": "array", "minItems": 3, "maxItems": 5, "items": {"type": "string"}}},
}

_NUM_GRADE = re.compile(r"(?<![\d.])[1-5]\s*등급")  # 요양원 등급은 A~E라 숫자 등급이 나오면 요양병원 등급이 섞인 것이다
_NUM = re.compile(r"(?<![\d.])-?\d+(?:\.\d+)?")  # 한글·영문에 붙은 숫자도 잡는다(전국3위, 상위10%)

_SYSTEM = """너는 병원 평가 자료를 쉬운 한국어로 풀어 쓰는 도우미다. 사용자가 주는 json 근거만 보고 이 병원을 설명하고, 답은 json 한 개로만 낸다.

규칙:
- 근거에 있는 숫자와 사실만 쓴다. 근거에 없는 숫자(순위, 전국 몇 위, 퍼센트, 연도 등)와 사실은 쓰지 않는다.
- 숫자는 근거 값을 그대로 쓰거나 소수 둘째 자리까지 반올림해서 쓴다.
- 품질 점수(축소점수 등)는 단위가 없는 참고 지표다. 공식 평가 결과처럼 말하지 않는다.
- "빅5만큼 좋다", "빅5와 같다"처럼 빅5와 같은 수준이라는 말은 쓰지 않는다.
- 올린항목은 점수를 올린 평가항목, 내린항목은 점수를 내린 평가항목이다. 값이 null이면 그 값은 말하지 않는다.
- 3문장에서 5문장으로 쓴다. 문장마다 한국어 평서체(~다)로 끝낸다.

출력 형식(json 한 개, 다른 글자 없이):
{"문장": ["첫째 문장이다.", "둘째 문장이다.", "셋째 문장이다."]}
"""


def evidence(conn, 병원키: str) -> dict | None:
    """품질 점수가 있는 병원의 근거 값 모음. 없으면 None. 값은 hospital_detail 결과를 옮긴 것이다."""
    d = hospital_detail(conn, 병원키)
    base, q = d["기본"], d["품질"]
    if base is None or q is None:
        return None

    def num(v):
        return None if v is None else float(v)

    grades = {}
    for r in d["평가"]:
        grades[r["항목명"]] = int(r["등급"]) if r["결과구분"] == "등급" and r["등급"] is not None else r["결과구분"]
    contrib = [{"항목명": r["항목명"], "기여": round(float(r["기여"]), 3)} for r in d["기여항목"]]  # 기여 내림차순
    up = [c for c in contrib if c["기여"] > 0][:3]
    down = [c for c in reversed(contrib) if c["기여"] < 0][:3]
    return {
        "병원명": base["병원명"], "종별명": base["종별명"], "시군구명": base["시군구명"],
        "등급": grades,
        "축소점수": num(q["축소점수"]), "원점수": num(q["원점수"]), "평가항목수": int(q["평가항목수"]),
        "규모예측점수": num(q["규모예측점수"]), "잔차": num(q["잔차"]),
        "숨은우수여부": bool(q["숨은우수여부"]),
        "올린항목": up, "내린항목": down,
    }


def extract_numbers(text: str) -> list[str]:
    return _NUM.findall(text)


def _values(obj, out: list):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, str):
        out += [float(s) for s in extract_numbers(obj)]
    elif isinstance(obj, dict):
        for k, v in obj.items():  # 항목명 같은 키 속 숫자도 근거다
            _values(k, out)
            _values(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _values(v, out)


def _allowed(ev: dict) -> set:
    vals: list[float] = []
    _values(ev, vals)
    ok = set()
    for v in vals:
        # 한계: 절댓값을 허용하므로 부호가 뒤집힌 말(실제 -0.5를 "0.5만큼 올렸다")은 못 거른다. 의미 방향은 대조하지 못한다.
        for x in (v, abs(v)):  # "-0.5"를 "0.5만큼 낮췄다"로 쓰는 것도 같은 값이다
            ok.add(round(x, 9))
            for nd in (0, 1, 2):
                ok.add(round(round(x, nd), 9))
    return ok


def check_numbers(text: str, ev: dict) -> list[str]:
    """근거에 없는 숫자 목록. 빈 목록이면 통과."""
    ok = _allowed(ev)
    return [s for s in extract_numbers(text) if round(float(s), 9) not in ok]


def _explain(ev: dict, system: str, llm, extra_check=None) -> dict:
    """근거 ev를 LLM에 보내고 숫자를 근거와 맞춰 본다. extra_check(text)가 이유를 돌려주면 그 이유로 버린다."""
    user = "근거(json):\n" + json.dumps(ev, ensure_ascii=False)
    try:
        res = llm(system, user, EXPLAIN_SCHEMA, thinking=False)
    except LLMUnavailable as error:
        return {"ok": False, "문장": [], "근거": ev, "걸린숫자": [], "이유": error.reason.value}
    sentences = [str(s) for s in res.get("문장", [])]
    bad = check_numbers(" ".join(sentences), ev)
    if bad:
        return {"ok": False, "문장": [], "근거": ev, "걸린숫자": bad, "이유": INVENTED}
    why = extra_check(" ".join(sentences)) if extra_check else None
    if why:
        return {"ok": False, "문장": [], "근거": ev, "걸린숫자": [], "이유": why}
    return {"ok": True, "문장": sentences, "근거": ev, "걸린숫자": [], "이유": None}


def explain_hospital(conn, 병원키: str, llm=ask_json) -> dict:
    """키: ok, 문장, 근거, 걸린숫자, 이유. LLM에는 근거 값만 보내고 사용자·관심병원 내용은 보내지 않는다."""
    ev = evidence(conn, 병원키)
    if ev is None:
        return {"ok": False, "문장": [], "근거": {}, "걸린숫자": [], "이유": "품질 점수가 없는 병원입니다"}
    return _explain(ev, _SYSTEM, llm)


# ===== 요양원 설명(Task 30). 요양원 등급(A~E, 건보공단)과 요양병원 등급(1~5, 심평원)은 다른 평가라 섞지 않는다. =====
_LTC_SYSTEM = """너는 장기요양 요양원 평가 자료를 쉬운 한국어로 풀어 쓰는 도우미다. 사용자가 주는 json 근거만 보고 이 요양원을 설명하고, 답은 json 한 개로만 낸다.

규칙:
- 근거에 있는 숫자와 사실만 쓴다. 근거에 없는 숫자(순위, 퍼센트, 연도 등)와 사실은 쓰지 않는다.
- 숫자는 근거 값을 그대로 쓰거나 소수 둘째 자리까지 반올림해서 쓴다.
- 요양원 등급은 건보공단 장기요양기관 평가의 A~E이고, 요양병원 등급(1~5, 심평원)과는 다른 평가다. 요양원 등급은 요양병원 등급과 섞지 않는다. 요양원 등급에 숫자를 붙이지 않고, 요양병원 등급이나 요양병원 기준으로 비교하지 않는다.
- 등급은 근거에 적힌 평가연도의 평가다. 이전주기가 true이면 2025년 이전 평가라 최근 평가와 같은 잣대가 아니라고 말한다. 등급이 null이면 평가 기록을 찾지 못했다고만 말한다.
- 수시평가는 정기평가와 기준이 다르다고 말한다.
- 요양보호사당정원과 간호인력당정원은 입소 정원을 인원으로 나눈 값이다. 값이 null이면 말하지 않는다. 법정 인력 배치 기준을 지켰는지 판단하지 않는다.
- 빈자리가 있는지는 모른다. 기관에 문의하라고 쓴다.
- 3문장에서 5문장으로 쓴다. 문장마다 한국어 평서체(~다)로 끝낸다.

출력 형식(json 한 개, 다른 글자 없이):
{"문장": ["첫째 문장이다.", "둘째 문장이다.", "셋째 문장이다."]}
"""


def ltc_evidence(conn, 기관코드: str) -> dict | None:
    """요양원 한 곳의 근거 값 모음. 입소시설이 아니면 None. 평가가 없어도 값은 만들어 등급을 None으로 둔다."""
    d = ltc_detail(conn, 기관코드)
    if d is None:
        return None

    def num(v, nd=2):
        return None if v is None else round(float(v), nd)

    ev = {
        "기관명": d["기관명"], "시도명": d["시도명"], "시군구명": d["시군구명"], "유형명": d["유형명"],
        "입소정원": int(d["입소정원"]),
        "요양보호사당정원": num(d["요양보호사당정원"]), "간호인력당정원": num(d["간호인력당정원"]),
        "요양원등급(A~E, 건보공단)": d["등급"], "평가연도": d["평가연도"], "이전주기": d["이전주기"],
        "수시평가연도": d["수시연도"], "수시평가등급": d["수시등급"],
        "등급이력": d["이력"], "연속A": d["연속A"], "직전대비": d["변화"],
    }
    sup = ltc_supply(conn, d["시군구코드"]) if d["시군구코드"] else None
    if sup is not None and sup["입소시설수"] > 0:
        med, _ = ltc_supply_median(conn)
        ev["시군구"] = {
            "입소시설수": int(sup["입소시설수"]), "입소정원": int(sup["입소정원"]),
            "고령천명당정원": num(sup["고령천명당정원"], 1), "전국중앙값": num(med, 1),
            "A정원비율(%, 평가연도 2025 기관만)": num(None if sup["A정원비율"] is None else sup["A정원비율"] * 100, 1),
            "일부기관시군구미확인": sup["대응누락"],
        }
    return ev


def _ltc_mix(text: str):
    return GRADE_MIX if _NUM_GRADE.search(text) else None


def explain_ltc(conn, 기관코드: str, llm=ask_json) -> dict:
    """키는 explain_hospital과 같다(ok, 문장, 근거, 걸린숫자, 이유). 요양원 등급(A~E)에 숫자 등급이 붙은 문장은 버린다."""
    ev = ltc_evidence(conn, 기관코드)
    if ev is None:
        return {"ok": False, "문장": [], "근거": {}, "걸린숫자": [], "이유": "입소시설(요양원)이 아닙니다"}
    return _explain(ev, _LTC_SYSTEM, llm, _ltc_mix)


_COMPARE_SCHEMA = {
    "type": "object",
    "required": ["확인순서"],
    "properties": {"확인순서": {"type": "array", "minItems": 2, "maxItems": 3, "items": {"type": "string"}}},
}


def explain_comparison(conn, selection, llm=ask_json) -> dict:
    """Gemini는 확인 순서만 고른다. 병원별 수치와 답변 문장은 서버가 만든다."""
    keys, code = selection
    details = [hospital_detail(conn, key) for key in keys]
    item = next((row for row in list_items(conn) if row["항목코드"] == code), None)
    if item is None or any(detail["기본"] is None for detail in details):
        return {"ok": False, "문장": [], "이유": "두 병원과 평가항목을 다시 골라 주세요."}

    name = item["항목명"]
    facts = []
    for detail in details:
        row = next((r for r in detail["평가"] if r["항목코드"] == code), None)
        grade = ("자료 미확인" if row is None else
                 f"{row['등급']}등급" if row["결과구분"] == "등급" else row["결과구분"])
        facts.append({"병원": detail["기본"]["병원명"], "공개결과": grade})
    grades = ", ".join(f"{row['병원']} {row['공개결과']}" for row in facts)
    controls = {
        "평가": f"{name} 공개 평가 결과는 {grades}입니다. 비교 전 기관별 평가 기간을 확인하세요.",
        "내원": "첫 진료 전에 의뢰서와 가져갈 검사 자료, 가능한 진료일을 각 병원에 물어보세요.",
        "교통": "같은 출발지에서 왕복 이동시간과 교통비를 확인하고 예상 방문 횟수로 합계를 비교하세요.",
    }
    prompt = json.dumps({"평가항목": name, "공개결과": facts, "확인항목": controls}, ensure_ascii=False)
    result = llm("두 병원에 문의하기 전에 확인하면 좋은 항목을 먼저 골라라. 확인항목의 키만 두세 개 써라. "
                 "새 설명, 순위, 숫자나 병원 이름을 답에 쓰지 마라.", prompt, _COMPARE_SCHEMA, retry_invalid=False)
    order = result.get("확인순서", [])
    if (not isinstance(order, list) or not 2 <= len(order) <= 3 or
            any(not isinstance(key, str) or key not in controls for key in order) or len(set(order)) != len(order)):
        return {"ok": False, "문장": [], "이유": "확인 순서를 읽지 못했습니다. 앞의 비교표를 확인해 주세요."}
    return {"ok": True, "문장": [controls[key] for key in order], "이유": None}
