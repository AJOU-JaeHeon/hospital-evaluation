"""화면 3의 병원 설명. LLM이 쓴 문장의 숫자를 DB 근거와 자동으로 맞춰 보고, 하나라도 근거에 없으면 버린다.
근거는 hospital_detail이 이미 가져온 값(축소점수·규모예측·잔차·기여 등)을 그대로 쓴다. 다시 계산하지 않는다."""
import json
import re

from 앱.llm import LLMUnavailable, ask_json
from 앱.질의 import hospital_detail

UNAVAILABLE = "LLM을 지금 쓸 수 없습니다"
INVENTED = "근거에 없는 숫자"

EXPLAIN_SCHEMA = {
    "type": "object",
    "required": ["문장"],
    "properties": {"문장": {"type": "array", "minItems": 3, "maxItems": 5, "items": {"type": "string"}}},
}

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


def explain_hospital(conn, 병원키: str, llm=ask_json) -> dict:
    """키: ok, 문장, 근거, 걸린숫자, 이유. LLM에는 근거 값만 보내고 사용자·관심병원 내용은 보내지 않는다."""
    ev = evidence(conn, 병원키)
    if ev is None:
        return {"ok": False, "문장": [], "근거": {}, "걸린숫자": [], "이유": "품질 점수가 없는 병원입니다"}
    user = "근거(json):\n" + json.dumps(ev, ensure_ascii=False)
    try:
        res = llm(_SYSTEM, user, EXPLAIN_SCHEMA, thinking=False)
    except LLMUnavailable:
        return {"ok": False, "문장": [], "근거": ev, "걸린숫자": [], "이유": UNAVAILABLE}
    sentences = [str(s) for s in res.get("문장", [])]
    bad = check_numbers(" ".join(sentences), ev)
    if bad:
        return {"ok": False, "문장": [], "근거": ev, "걸린숫자": bad, "이유": INVENTED}
    return {"ok": True, "문장": sentences, "근거": ev, "걸린숫자": [], "이유": None}
