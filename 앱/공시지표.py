"""병원 화면이 사용하는 대장암 적정성 평가 시범판."""

from pymysql.constants.ER import NO_SUCH_TABLE
from pymysql.err import ProgrammingError

from db import load_sql, query

항목코드 = "12"
공시차수코드 = "HIRA-17-2-1"
자료판번호 = 1
대상군코드 = "대장암공시"
차수명 = "2주기 1차"

_공시조회 = load_sql("질의/3_대장암공시.sql")
_판정보 = ("공시차수코드", "자료판번호", "평가주기", "평가차수", "진료시작일", "진료종료일",
         "자료확인일", "평가안내URL", "차수결과", "차수등급", "기관원문URL")
_지표정보 = ("지표코드", "지표명", "평가영역", "분자정의", "분모정의", "적용및제외조건",
          "정의출처URL", "기관기준유형", "전체병원기준비율", "전체병원기준URL",
          "공시상태", "공시비율", "예측재입원율상한")


def colorectal_disclosure(conn, hospital_key, assessments):
    """같은 평가 차수의 기관 비율과 기준을 읽는다. 차수 미확인 등급은 기존 결과로만 설명한다."""
    existing = next((row for row in assessments if row["항목코드"] == 항목코드), None)
    params = {"병원키": hospital_key, "공시차수코드": 공시차수코드,
              "자료판번호": 자료판번호, "대상군코드": 대상군코드}
    try:
        rows = query(conn, _공시조회, params)
    except ProgrammingError as error:
        if error.args[0] != NO_SUCH_TABLE:
            raise
        # 시범 자료판을 적재하기 전에도 기존 병원 상세를 제공한다.
        conn.rollback()
        return None
    if not rows or (rows[0]["차수결과"] is None and existing is None):
        return None

    panel = {key: rows[0][key] for key in _판정보}
    panel["기존결과"] = existing["결과구분"] if existing else None
    panel["지표"] = [{key: row[key] for key in _지표정보} for row in rows]
    return panel
