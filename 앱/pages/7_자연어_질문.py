"""화면 7. 자연어로 묻기 (처리 P28, 명세서 문장 44). LLM이 쓴 SQL을 검사하고 읽기 전용 계정으로 실행한다.
사용자·관심병원 표와 개인정보는 LLM에도 읽기 전용 계정에도 보이지 않는다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import pymysql  # noqa: E402
import streamlit as st  # noqa: E402

from 앱.공통 import footer, md_safe, setup  # noqa: E402
from 앱.llm import LLMUnavailable  # noqa: E402
from 앱.문구 import GEMINI_DATA_NOTICE  # noqa: E402
from 앱.연결 import get_conn, get_reader_conn  # noqa: E402
from 앱.자연어 import EXAMPLES, answer_question  # noqa: E402

PRIVACY = (
    "질문에 이름·연락처 같은 개인 정보를 쓰지 마세요. 진료기록·위치 좌표·비밀 정보도 입력하지 마세요. "
    "질문하기를 누르면 질문 원문과 공개 데이터의 표 구조를 Google Gemini에 보냅니다. " + GEMINI_DATA_NOTICE
)
PERMISSION_SQL = "UPDATE v_llm_병원 SET 병원명 = 병원명 WHERE 1 = 0"

setup("자연어로 묻기")
st.caption(PRIVACY)
conn = get_conn()
try:
    reader = get_reader_conn()
except Exception:
    st.warning("읽기 전용 계정에 연결할 수 없습니다")
    footer()
    st.stop()


def use_example(text):
    st.session_state["질문"] = text


question = st.text_input("질문", key="질문", max_chars=300)
cols = st.columns(len(EXAMPLES))
for i, (c, ex) in enumerate(zip(cols, EXAMPLES)):
    c.button(ex, key=f"예시{i}", on_click=use_example, args=(ex,))

if st.button("질문하기", key="질문하기", type="primary") and question.strip():
    st.session_state.pop("자연어결과", None)
    try:
        with st.spinner("LLM이 SQL을 쓰는 중입니다"):
            st.session_state["자연어결과"] = answer_question(conn, reader, question.strip())
    except LLMUnavailable as error:
        st.warning(error.reason.value)

r = st.session_state.get("자연어결과")
if r:
    st.subheader("LLM이 쓴 SQL")
    st.code(r["sql"], language="sql")
    st.write(md_safe(r["설명"]))
    if r["거절이유"]:
        st.error(md_safe(f"검사에서 거절했습니다: {r['거절이유']}"))
    else:
        st.success("코드 검사를 통과했습니다(최종 확인은 DB 권한)")
        if r["실행오류"]:
            st.error(md_safe(f"실행하지 못했습니다. {r['실행오류']}"))
        else:
            st.subheader("EXPLAIN")
            if r.get("explain_안내"):
                st.info(r["explain_안내"])
            else:
                st.dataframe(pd.DataFrame(r["explain"]), hide_index=True)
            st.subheader("결과")
            st.dataframe(pd.DataFrame(r["rows"]), hide_index=True)
            st.caption(f"{len(r['rows'])}행, {r['ms']} ms" + (" (100행에서 잘림)" if r["잘림"] else ""))
    st.caption("LLM이 쓴 SQL입니다. 결과는 DB에서 나온 값입니다.")

with st.expander("DB 권한 확인"):
    st.write("LLM과 무관한 고정 문장을 읽기 전용 계정으로 실행합니다. 코드 검사를 거치지 않으므로 DB 권한이 막는지 보입니다.")
    st.code(PERMISSION_SQL, language="sql")
    if st.button("실행", key="권한확인"):
        try:
            with reader.cursor() as cur:
                # 질문 실행이 세션을 READ ONLY로 걸어 두었다. 그대로면 권한 오류(1142) 대신 1792가 나온다
                cur.execute("SET SESSION TRANSACTION READ WRITE")
                cur.execute(PERMISSION_SQL)
            reader.rollback()
            st.error("막히지 않았습니다. 읽기 전용 계정의 권한을 확인해야 합니다")
        except pymysql.err.MySQLError as e:
            reader.rollback()
            st.code(f"오류 {e.args[0]}: {e.args[1]}")

footer()
