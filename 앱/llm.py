"""Gemini 호출 한 곳. 시험은 client를 가짜로 넘기거나 이 모듈을 쓰는 함수를 바꾼다.
키(GEMINI_API_KEY)는 .env에서만 읽고, 오류 메시지·로그에 넣지 않는다."""
import json
import logging
import os
from enum import Enum
from pathlib import Path

from openai import APIConnectionError, APITimeoutError

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent

MODEL = "gemini-3.5-flash-lite"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_ATTEMPTS = 2
logger = logging.getLogger(__name__)


class Failure(Enum):
    UNKNOWN = "LLM을 지금 쓸 수 없습니다"
    TIMEOUT = "Gemini 응답을 기다리는 시간이 초과됐습니다. 잠시 뒤 다시 시도해 주세요."
    AUTH = "Gemini 인증 또는 접근 권한을 확인해 주세요."
    QUOTA = "Gemini 요청 한도에 도달했습니다. 잠시 뒤 다시 시도하거나 할당량을 확인해 주세요."
    CONNECTION = "Gemini 서버에 연결할 수 없거나 서버 오류가 발생했습니다. 잠시 뒤 다시 시도해 주세요."
    REQUEST = "Gemini가 요청을 처리할 수 없습니다. 모델과 요청 형식을 확인해 주세요."


class LLMUnavailable(Exception):
    """사용자 화면에는 미리 정한 안내만 보낸다."""

    def __init__(self, reason=Failure.UNKNOWN):
        self.reason = reason if isinstance(reason, Failure) else Failure.UNKNOWN
        super().__init__(self.reason.value)


def _failure(error: Exception) -> Failure:
    status = getattr(error, "status_code", None)
    if isinstance(error, (APITimeoutError, TimeoutError)) or status in (408, 504):
        return Failure.TIMEOUT
    if status == 429:
        return Failure.QUOTA
    if status in (401, 403):
        return Failure.AUTH
    if status == 400:
        # Gemini는 잘못된 키도 HTTP 400으로 보낼 수 있다. 본문의 고정 식별자만 비교한다.
        body = getattr(error, "body", None)
        if isinstance(body, dict):
            detail = body.get("error", body)
            items = detail.get("details") if isinstance(detail, dict) else None
            if isinstance(items, list) and any(isinstance(item, dict) and
                                               item.get("reason") == "API_KEY_INVALID" for item in items):
                return Failure.AUTH
    if isinstance(status, int) and 400 <= status < 500:
        return Failure.REQUEST
    if isinstance(error, (APIConnectionError, ConnectionError)) or isinstance(status, int) and 500 <= status < 600:
        return Failure.CONNECTION
    return Failure.UNKNOWN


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
        raise LLMUnavailable()
    from openai import OpenAI
    return OpenAI(api_key=key, base_url=BASE_URL, max_retries=0, timeout=30.0)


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
    usage = {"입력": 0, "캐시적중": 0, "출력": 0}
    for _ in range(MAX_ATTEMPTS if retry_invalid else 1):
        try:
            resp = client.chat.completions.create(**kwargs)
        except Exception as error:
            reason = _failure(error)
            status = getattr(error, "status_code", None)
            logger.warning("Gemini 요청 실패 category=%s http_status=%s exception=%s",
                           reason.name, status if type(status) is int else "none",
                           type(error).__name__)
            raise LLMUnavailable(reason) from None
        for name, count in _usage(resp).items():
            usage[name] = None if count is None or usage[name] is None else usage[name] + count
        if not resp.choices:
            raise LLMUnavailable()
        choice = resp.choices[0]
        if choice.finish_reason != "stop":
            raise LLMUnavailable()
        content = choice.message.content or ""
        if not content.strip():
            continue
        try:
            obj = json.loads(content)
        except ValueError:
            continue
        if check_shape(obj, schema):
            continue
        obj["_usage"] = usage
        obj["_model"] = getattr(resp, "model", None)
        return obj
    raise LLMUnavailable()
