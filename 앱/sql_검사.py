"""LLM이 쓴 SQL의 코드 쪽 1차 검사. 최종 방어는 읽기 전용 계정의 DB 권한이다."""
import re

_FORBIDDEN = ("INSERT", "UPDATE", "DELETE", "REPLACE", "DROP", "CREATE", "ALTER", "TRUNCATE", "RENAME",
              "GRANT", "REVOKE", "CALL", "DO", "HANDLER", "LOAD", "SET", "LOCK", "UNLOCK", "INTO", "OUTFILE",
              "DUMPFILE", "SLEEP", "BENCHMARK", "LOAD_FILE", "SHOW", "USE", "TABLE", "VALUES")
_FORBIDDEN_RE = re.compile(r"\b(" + "|".join(_FORBIDDEN) + r")\b", re.I)
_FOR_RE = re.compile(r"\bFOR\s+(UPDATE|SHARE)\b|\bLOCK\s+IN\s+SHARE\s+MODE\b", re.I)
# FROM 절(표 참조 구간)이 끝나는 낱말. JOIN ... ON 뒤 쉼표 조인도 구간 안에서 잡으려고 JOIN·ON은 넣지 않는다
_STOP = {"WHERE", "GROUP", "ORDER", "HAVING", "LIMIT", "UNION", "WINDOW", "FOR", "INTERSECT", "EXCEPT"}
_STR_RE = re.compile(r"'(?:[^'\\]|\\.|'')*'|\"(?:[^\"\\]|\\.|\"\")*\"")
_WORD = re.compile(r"[\w가-힣]+")
_CTE_RE = re.compile(r"(?:\bWITH\s+(?:RECURSIVE\s+)?|,\s*)`?([\w가-힣]+)`?\s+AS\s*\(", re.I)
_REF_RE = re.compile(r"\b(?:FROM|STRAIGHT_JOIN|JOIN)\s+(\(|`[^`]+`(?:\.`[^`]+`)?|[\w가-힣]+(?:\.[\w가-힣]+)?)", re.I)
# FROM·JOIN 바로 뒤 여는 괄호 다음 낱말. 부분 질의(SELECT·WITH)만 허용하고 (사용자) 같은 괄호 표 이름은 거절한다
_PAREN_RE = re.compile(r"\b(?:FROM|STRAIGHT_JOIN|JOIN)\s*\(+\s*([\w가-힣`]*)", re.I)


def _from_segments(sql: str):
    """FROM 뒤 첫 키워드·닫는 괄호 전까지 글자. 쉼표 조인을 찾는 데 쓴다."""
    for m in re.finditer(r"\bFROM\b", sql, re.I):
        depth, i, end = 0, m.end(), m.end()
        while i < len(sql):
            ch = sql[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and ch.isalpha():
                w = _WORD.match(sql, i)
                if w.group(0).upper() in _STOP:
                    break
                i = w.end() - 1
            i += 1
        yield sql[m.end():i], depth


def check_llm_sql(sql: str, allowed: tuple[str, ...]) -> str | None:
    """통과면 None, 아니면 거절 이유(한국어 한 줄)."""
    s = sql.strip()
    if s.endswith(";"):
        s = s[:-1].rstrip()
    if not s:
        return "SQL이 비어 있습니다"
    if ";" in s:
        return "문장이 둘 이상입니다"
    if "--" in s or "/*" in s or "*/" in s or "#" in s:
        return "주석은 쓸 수 없습니다"
    if not re.match(r"(SELECT|WITH)\b", s, re.I):
        return "SELECT 또는 WITH로 시작하는 조회만 허용합니다"
    m = _FORBIDDEN_RE.search(s)
    if m:
        return f"허용하지 않는 낱말입니다: {m.group(1).upper()}"
    if _FOR_RE.search(s):
        return "잠금 조회(FOR UPDATE 등)는 허용하지 않습니다"
    s = _STR_RE.sub("''", s)  # 이름 검사는 문자열 리터럴 안을 보지 않는다(가짜 CTE·표 이름 방지)
    ctes = set(_CTE_RE.findall(s))
    ok = set(allowed) | ctes
    for first in _PAREN_RE.findall(s):
        if first.upper() not in ("SELECT", "WITH"):
            return "FROM·JOIN 뒤 괄호에는 SELECT나 WITH만 쓸 수 있습니다"
    for ref in _REF_RE.findall(s):
        if ref == "(":
            continue
        name = ref.replace("`", "")
        if name not in ok:
            return f"허용하지 않는 표·뷰입니다: {name}"
    for seg, _ in _from_segments(s):
        depth = 0
        for ch in seg:
            depth += (ch == "(") - (ch == ")")
            if ch == "," and depth == 0:
                return "쉼표 조인은 쓸 수 없습니다. JOIN … ON을 쓰세요"
    return None


def limit_rows(sql: str, n: int = 100) -> str:
    """결과를 n행으로 제한하는 감싸는 질의. n+1행을 가져와 잘렸는지 안다."""
    return f"SELECT * FROM ({sql.strip().rstrip(';').rstrip()}) AS t LIMIT {n + 1}"
