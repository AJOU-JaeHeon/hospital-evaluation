"""Gemini 호출 한 곳. 시험은 client를 가짜로 넘기거나 이 모듈을 쓰는 함수를 바꾼다.
키(GEMINI_API_KEY)는 .env에서만 읽고, 오류 메시지·로그에 넣지 않는다."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent

MODEL = "gemini-3.1-flash-lite"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_ATTEMPTS = 2


class LLMUnavailable(Exception):
    """키가 없거나 호출이 실패했다. 메시지에는 키 값을 넣지 않는다."""


_TYPES = {"object": dict, "string": str, "array": list}


def check_shape(obj, schema: dict) -> str | None:
    """우리 스키마 부분집합(type object/string/array, required, properties, items, minItems, maxItems)만 검사한다.
    통과면 None, 아니면 이유."""
    t = schema.get("type")
    if t in _TYPES and not isinstance(obj, _TYPES[t]):
        return f"형식이 {t}이(가) 아닙니다"
    if t == "object":
        for k in schema.get("required", []):
            if k not in obj:
                return f"필수 키 '{k}'가 없습니다"
        for k, sub in schema.get("properties", {}).items():
            if k in obj:
                why = check_shape(obj[k], sub)
                if why:
                    return f"{k}: {why}"
    if t == "array":
        if len(obj) < schema.get("minItems", 0):
            return f"항목이 {schema['minItems']}개보다 적습니다"
        if "maxItems" in schema and len(obj) > schema["maxItems"]:
            return f"항목이 {schema['maxItems']}개보다 많습니다"
        for i, x in enumerate(obj):
            if "items" in schema:
                why = check_shape(x, schema["items"])
                if why:
                    return f"[{i}]: {why}"
    return None


def _make_client():
    load_dotenv(ROOT / ".env", override=False)
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise LLMUnavailable("API 키가 설정되어 있지 않습니다")
    from openai import OpenAI
    return OpenAI(api_key=key, base_url=BASE_URL, max_retries=0)


def _usage(resp) -> dict:
    u = getattr(resp, "usage", None)
    prompt = getattr(u, "prompt_tokens", None)
    completion = getattr(u, "completion_tokens", None)
    total = getattr(u, "total_tokens", None)
    if total is not None and prompt is not None:
        completion = total - prompt  # 사고 토큰까지 포함한 총 사용량을 기준으로 한다.
    details = getattr(u, "prompt_tokens_details", None)
    return {"입력": prompt, "캐시적중": getattr(details, "cached_tokens", None) or 0,
            "출력": completion}


def ask_json(system: str, user: str, schema: dict, thinking: bool = False, client=None, *, retry_invalid: bool = True) -> dict:
    """Gemini에 JSON 스키마를 보낸다. JSON이 비었거나 형식이 다르면 한 번 더 요청한다."""
    if client is None:
        client = _make_client()
    kwargs = dict(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}},
        max_tokens=4000,
        reasoning_effort="low" if thinking else "minimal",
    )
    why = ""
    usage = {"입력": 0, "캐시적중": 0, "출력": 0}
    for _ in range(MAX_ATTEMPTS if retry_invalid else 1):
        try:
            resp = client.chat.completions.create(**kwargs)
        except Exception as e:  # 401·402·429·5xx·네트워크. 메시지에는 종류만 쓴다
            code = getattr(e, "status_code", None)
            raise LLMUnavailable(f"호출 실패({type(e).__name__}{f' {code}' if code else ''})") from None
        for name, count in _usage(resp).items():
            usage[name] = None if count is None or usage[name] is None else usage[name] + count
        if not resp.choices:
            raise LLMUnavailable("응답에 선택 결과가 없습니다")
        choice = resp.choices[0]
        if choice.finish_reason != "stop":
            raise LLMUnavailable(f"응답이 끝까지 오지 않았습니다({choice.finish_reason})")
        content = choice.message.content or ""
        if not content.strip():
            why = "응답 내용이 비어 있습니다"
            continue
        try:
            obj = json.loads(content)
        except ValueError:
            why = "응답이 JSON이 아닙니다"
            continue
        bad = check_shape(obj, schema)
        if bad:
            why = f"응답 모양이 다릅니다({bad})"
            continue
        obj["_usage"] = usage
        obj["_model"] = getattr(resp, "model", None)
        return obj
    raise LLMUnavailable(why)
