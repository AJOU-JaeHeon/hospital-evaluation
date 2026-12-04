"""LLM이 쓴 SQL의 정확도 측정. 질문마다 LLM SQL과 정답 SQL을 실행해 결과 값이 같은지 본다.
실제 호출은 main(--yes)에서만 일어나며 사용자 승인 뒤에 한다(Task 32). 시험은 가짜 llm으로 돈다."""
import csv
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import LLM_VIEWS, connect, connect_reader, query, require_yes, target_db_name  # noqa: E402
from 앱.llm import MAX_ATTEMPTS, MODEL, ask_json  # noqa: E402
from 앱.sql_검사 import limit_rows  # noqa: E402
from 앱.자연어 import MAX_ROWS, _RULES, answer_question  # noqa: E402

QUESTIONS_PATH = ROOT / "평가" / "자연어질문.csv"
RESULT_PATH = ROOT / "결과" / "LLM_정확도.md"
_EST_OUT_TOKENS = 300  # 호출 하나가 낼 출력 토큰의 어림값(thinking 포함 여유)


def load_questions(path=QUESTIONS_PATH) -> list[dict]:
    """열: 번호, 질문, 정답SQL, 순서중요(0/1 → int), 출처."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["순서중요"] = int(r["순서중요"])
    return rows


def _norm(v):
    """숫자는 소수 넷째 자리까지 반올림해 같은 값으로 본다. 나머지는 글자로 비교한다."""
    if v is None:
        return None
    if isinstance(v, (bool, int, float, Decimal)):
        return round(float(v), 4)
    if isinstance(v, (date,)):
        return v.isoformat()
    return str(v)


def _tuples(rows: list[dict]) -> list[tuple]:
    return [tuple(_norm(v) for v in r.values()) for r in rows]


def same_result(a: list[dict], b: list[dict], ordered: bool) -> bool:
    """열 이름은 무시하고 각 행의 값 튜플로 비교한다. ordered가 아니면 다중집합 비교."""
    ta, tb = _tuples(a), _tuples(b)
    return ta == tb if ordered else Counter(ta) == Counter(tb)


def evaluate(conn, reader_conn, questions: list[dict], llm=ask_json) -> list[dict]:
    """문항마다 LLM에게 묻고 정답 SQL과 결과를 견준다. conn은 정답 SQL과 스키마 읽기, reader_conn은 LLM SQL 실행.
    LLMUnavailable은 막지 않고 올려 보낸다(일부만 재서 정확도를 왜곡하지 않으려고)."""
    models: list = []

    def spy(*args, **kwargs):
        out = llm(*args, **kwargs)
        models.append(out.get("_model"))
        return out

    results = []
    for q in questions:
        models.clear()
        res = answer_question(conn, reader_conn, q["질문"], llm=spy)
        gold = query(conn, limit_rows(q["정답SQL"], MAX_ROWS))[:MAX_ROWS]
        usage = res.get("usage") or {}
        inp, out = usage.get("입력"), usage.get("출력")
        tokens = inp + out if inp is not None and out is not None else None
        reason = res["거절이유"] or res["실행오류"]
        ok = reason is None and same_result(res["rows"], gold, bool(q["순서중요"]))
        results.append({"번호": q["번호"], "정답여부": ok, "거절이유": res["거절이유"], "실행오류": res["실행오류"],
                        "LLM_SQL": res["sql"], "토큰": tokens,
                        "입력토큰": inp, "출력토큰": out,
                        "모델": models[0] if models else None})
    return results


def estimate(n_questions: int) -> tuple[int, int]:
    """재시도 전 추정 입력·출력 토큰 수. 규칙 글자 수와 뷰 목록 몫으로 어림한다."""
    per_in = len(_RULES) // 2 + 400
    return n_questions * per_in, n_questions * _EST_OUT_TOKENS


def total_tokens(results) -> str:
    if any(r["토큰"] is None for r in results):
        return "공급자 사용량 일부 미보고"
    return str(sum(r["토큰"] for r in results))


def write_report(path, questions, results, db_name, today=None) -> None:
    today = today or date.today().isoformat()
    n = len(results)
    right = sum(r["정답여부"] for r in results)
    refused = sum(1 for r in results if r["거절이유"])
    errors = sum(1 for r in results if r["실행오류"])
    tokens = total_tokens(results)
    resp_models = sorted({r["모델"] for r in results if r["모델"]})
    by_id = {q["번호"]: q for q in questions}
    lines = [
        "# LLM SQL 정확도", "",
        f"- 측정일: {today}",
        f"- 모델 ID: {MODEL}(요청), {', '.join(resp_models) or '응답에 없음'}(응답 `_model`)",
        f"- DB: {db_name}",
        f"- 문항 수: {n}",
        f"- 정확도: {right}/{n} = {right / n:.1%}" if n else "- 정확도: 문항 없음",
        f"- 거절 수: {refused}",
        f"- 실행 오류 수: {errors}",
        f"- 총 토큰: {tokens}",
        "- 정답 기준: LLM SQL을 읽기 전용 계정으로 실행한 결과가 정답 SQL 결과와 같은 값이다. 열 이름은 보지 않고, 숫자는 소수 넷째 자리까지 같으면 같다. 순서중요 문항만 행 순서를 본다.",
        "- 질문 문장은 팀이 만든 시험 입력이다.", "",
        "| 번호 | 질문 | 정답 | 거절·오류 | 토큰 |", "|---|---|---|---|---|",
    ]
    for r in results:
        why = (r["거절이유"] or r["실행오류"] or "").replace("|", "/").replace("\n", " ")
        cell = r["토큰"] if r["토큰"] is not None else "미보고"
        lines.append(f"| {r['번호']} | {by_id[r['번호']]['질문']} | {'O' if r['정답여부'] else 'X'} | {why} | {cell} |")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> None:
    db_name = target_db_name()
    questions = load_questions()
    n = len(questions)
    inp, out = estimate(n)
    # Gemini 3.5 Flash-Lite 표준 텍스트 요금, 2026-12-02.
    # https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite
    paid_usd = (inp * 0.30 + out * 2.50) / 1_000_000
    require_yes(argv, f"`{db_name}` DB에서 {MODEL}에 {n}문항을 보낸다. 기본 {n}회, "
                      f"응답 형식 재시도를 포함해 최대 {n * MAX_ATTEMPTS}회 호출한다. "
                      f"재시도 전 추정 입력 {inp:,}·출력 {out:,}토큰, "
                      f"무료 등급은 무료, 유료 표준 요금은 약 US${paid_usd:.3f}이다(캐시 할인 제외). "
                      "실제 토큰과 요금은 응답 길이와 재시도에 따라 달라진다. 결과/LLM_정확도.md도 다시 쓴다.")
    conn = connect(db_name)
    try:
        reader = connect_reader(db_name)
        try:
            results = evaluate(conn, reader, questions)
        finally:
            reader.close()
        write_report(RESULT_PATH, questions, results, db_name)
        print(f"정확도 {sum(r['정답여부'] for r in results)}/{len(results)}, 총 토큰 {total_tokens(results)}")
    finally:
        conn.close()


if __name__ == "__main__":
    main(sys.argv[1:])
