"""화면 8과 화면 4·5·홈의 요양원 확장(Task 28). 시험 DB에 장기요양 fixture를 올려 AppTest로 돌린다."""
import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from db import execute, query, run_sql_file
from 앱.질의 import list_ltc_favorites, ltc_ranking_exclusions, ltc_sido_supply, ltc_supply_ranking
from 적재.장기요양_적재 import load_ltc

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
P8 = str(ROOT / "앱" / "pages" / "8_부모님_모실_곳.py")
P4 = str(ROOT / "앱" / "pages" / "4_지역_통계.py")
P5 = str(ROOT / "앱" / "pages" / "5_관심_병원.py")
HOME = str(ROOT / "앱" / "app.py")
L1, L3 = "11111000001", "11111000003"


@pytest.fixture(autouse=True)
def fresh_connection(monkeypatch):
    monkeypatch.setenv("DB_NAME", "hospital_test")
    st.cache_resource.clear()
    yield
    st.cache_resource.clear()


@pytest.fixture
def ltc(sample_db, tmp_path):
    run_sql_file(sample_db, FIX / "장기요양_소규모.sql")
    for 판, rows in json.loads((FIX / "장기요양_평가_소규모.json").read_text(encoding="utf-8")).items():
        (tmp_path / f"장기요양평가_{판}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    load_ltc(sample_db, FIX / "장기요양_소규모.xlsx", tmp_path)
    return sample_db


def run8(sido="110000", sggu="110001"):
    at = AppTest.from_file(P8).run(timeout=60)
    at.selectbox(key="시도").select(sido).run(timeout=60)
    at.selectbox(key="시군구").select(sggu).run(timeout=60)
    assert not at.exception
    return at


def texts(at):
    out = [c.value for c in at.caption] + [m.value for m in at.markdown] + [i.value for i in at.info]
    out += [s.value for s in at.success] + [w.value for w in at.warning]
    for df in at.dataframe:
        out += [str(v) for row in df.value.values.tolist() for v in row]
    return out


def has(at, s):
    return any(s in t.replace("\\~", "~") for t in texts(at))   # 화면에는 ~를 \\~로 보낸다(취소선 방지)


def test_page8_lists_both(ltc):
    at = run8()
    assert len(at.dataframe) == 2
    assert len(at.dataframe[0].value) == 3       # 요양원 3행
    assert len(at.dataframe[1].value) == 1       # 요양병원 1행
    assert has(at, "요양원 등급(A~E, 건보공단)과 요양병원 등급(1~5, 심평원)은 서로 다른 평가입니다.")
    assert has(at, "빈자리는 기관에 문의하세요. 등급은 표시한 해의 평가입니다.")
    assert has(at, "평가 지표는 주기마다 다릅니다")
    assert has(at, "입소 정원에 치매전담실 정원은 넣지 않았습니다")
    assert has(at, "고령 인구는 2026년 10월 주민등록 기준")
    # 차이 설명 상자: 사용자가 승인한 법령 문장 3개와 출처
    assert has(at, "노인요양시설은 치매·중풍 등 노인성질환 등으로 심신에 상당한 장애가 발생하여 도움을 필요로 하는 노인을 입소시키는 시설이다.")
    assert has(at, "출처: 노인복지법 제34조제1항(노인의료복지시설)")
    assert has(at, "요양병원은 의료법상 병원급 의료기관의 하나로, 의사·치과의사 또는 한의사가 주로 입원환자를 대상으로 의료행위를 하는 곳이다.")
    assert has(at, "출처: 의료법 제3조제2항제3호 라목")
    assert has(at, "노인장기요양보험의 시설급여는 장기요양기관에 장기간 입소한 수급자에게 신체활동 지원 및 심신기능의 유지·향상을 위한 교육·훈련 등을 제공하는 급여이다.")
    assert has(at, "출처: 노인장기요양보험법 제23조제1항제2호")
    assert not has(at, "출처를 확인한 설명을 준비 중입니다")


def test_page8_marks_old_cycle(ltc):
    at = run8("260000", "260001")
    assert has(at, "이전 주기 평가")
    assert has(at, "정기평가와 기준이 다릅니다")


def test_page8_no_grade_text(ltc):
    at = run8()
    df = at.dataframe[0].value
    row = df[df["기관명"] == "시험요양원3"].iloc[0]
    assert "이 기관의 평가 기록을 찾지 못했습니다(기관 재지정 등으로 기관 기호가 바뀌면 이전 평가가 이어지지 않습니다)" in row["비고"]
    assert row["등급"] == "평가 없음"


def test_page8_null_ratio_shows_dash(ltc):
    at = run8()
    df = at.dataframe[0].value
    row = df[df["기관명"] == "시험공동생활가정2"].iloc[0]          # 간호 0명
    assert row["간호인력 1명당 정원"] == "—" and row["요양보호사 1명당 정원"] == "3.0"


def test_page8_empty_sggu(ltc):
    at = run8("210000", "210001")
    assert any("이 시군구에는 요양원이 없습니다" in i.value for i in at.info)
    assert any("요양원 없음" in i.value for i in at.info)       # 공급 지표 자리에도 0으로 비교하지 않는다


def test_page8_view_filter(ltc):
    at = AppTest.from_file(P8).run(timeout=60)
    at.selectbox(key="시도").select("110000").run(timeout=60)
    at.radio(key="보기").set_value("요양병원").run(timeout=60)
    assert len(at.dataframe) == 1 and len(at.dataframe[0].value) == 1


def test_page8_add_favorite(ltc):
    at = run8()
    at.selectbox(key="요양_기관").select(L1)
    at.button(key="요양_담기").click().run(timeout=60)
    assert [r["기관코드"] for r in list_ltc_favorites(ltc, 1)] == [L1]
    at.button(key="요양_담기").click().run(timeout=60)
    assert any("이미 등록한 요양원입니다" in w.value for w in at.warning)
    at5 = AppTest.from_file(P5).run(timeout=60)
    assert not at5.exception
    assert any("시험요양원1" in m.value for m in at5.markdown)


def test_page5_remove_ltc_favorite(ltc):
    execute(ltc, "INSERT INTO 관심요양기관 (사용자번호, 기관코드) VALUES (1, %s)", (L3,))
    at5 = AppTest.from_file(P5).run(timeout=60)
    at5.button(key=f"요양삭제_{L3}").click().run(timeout=60)
    assert list_ltc_favorites(ltc, 1) == []


def test_page4_supply_section(ltc):
    at = AppTest.from_file(P4).run(timeout=90)
    assert not at.exception
    assert any(s.value == "요양 자리" for s in at.subheader)
    assert any("일부 기관의 시군구를 확인하지 못해 순위에서 뺐습니다" in c.value for c in at.caption)
    assert any("고령 인구는 2026년 10월 주민등록 기준" in c.value for c in at.caption)


def test_ranking_excludes_zero_facility_sggu(ltc):
    execute(ltc, "INSERT INTO 인구 (시군구코드, 통계연월, 총인구수, 세대수, 고령인구수) VALUES ('210001','202609',90000,30000,9000)")
    assert [r["시군구코드"] for r in ltc_supply_ranking(ltc)] == ["260001"]     # 210001은 정원 0이라도 순위에 없다
    assert ltc_ranking_exclusions(ltc) == {"요양원없음": 1, "대응누락": 1}
    at = AppTest.from_file(P4).run(timeout=90)
    assert any("요양원(입소시설)이 없는 시군구 1곳은" in c.value for c in at.caption)


def test_home_ltc_card(ltc):
    at = AppTest.from_file(HOME).run(timeout=90)
    assert not at.exception
    m = [x for x in at.metric if x.label == "요양원(입소시설)"]
    assert len(m) == 1 and m[0].value == "5"          # fixture 입소기관 5곳
    assert any("장기요양 시설 현황 기준일: 2026-06-10" in w.value for w in at.markdown)


def _add_sggu(conn, code, sido, name, admin=None):
    execute(conn, "INSERT INTO 시군구 (시군구코드, 시도코드, 시군구명, 행정기관코드) VALUES (%s,%s,%s,%s)", (code, sido, name, admin))


def test_page8_zero_from_unmatched_sido_is_not_called_empty(ltc):
    _add_sggu(ltc, "110002", "110000", "시험구", "1122000000")      # 서울에는 시군구를 못 찾은 기관(L6)이 있다
    at = run8("110000", "110002")
    assert has(at, "시군구를 확인하지 못한 기관이 있어, 이 시군구에 요양원이 있는지 알 수 없습니다")
    assert not has(at, "이 시군구에는 요양원이 없습니다") and not has(at, "요양원 없음")


def test_page8_zero_without_admin_code_is_not_called_empty(ltc):
    _add_sggu(ltc, "260002", "260000", "코드없는구")                  # 화성시 312500과 같은 꼴: 행정기관코드 없음, 인구 없음
    at = run8("260000", "260002")
    assert has(at, "요양원이 없다는 뜻이 아닙니다")
    assert not has(at, "이 시군구에는 요양원이 없습니다") and not has(at, "요양원 없음")


def test_sido_with_codeless_sggu_stays_in_bar_chart(ltc):
    _add_sggu(ltc, "260002", "260000", "코드없는구")
    by = {r["시도코드"]: r for r in ltc_sido_supply(ltc)}
    assert by["260000"]["고령없음수"] == 0 and by["260000"]["대응누락수"] == 0
    assert by["260000"]["고령천명당정원"] == pytest.approx(5.0)     # 50명 / 고령 10,000명
    assert by["110000"]["대응누락수"] == 1                          # 서울은 빠지고 이유가 화면에 나온다
    execute(ltc, "UPDATE 시군구 SET 행정기관코드='2600000000' WHERE 시군구코드='260002'")
    assert {r["시도코드"]: r for r in ltc_sido_supply(ltc)}["260000"]["고령없음수"] == 1   # 코드가 있는데 고령 인구가 비면 뺀다
    at = AppTest.from_file(P4).run(timeout=90)
    assert any("막대 그림에서 뺀 시도(시군구를 확인하지 못한 기관이 있음): 서울" in c.value for c in at.caption)
    assert any("막대 그림에서 뺀 시도(고령 인구가 빈 시군구가 있음): 부산, 울산" in c.value for c in at.caption)


def test_md_safe_escapes_tilde():
    from 앱.공통 import md_safe
    assert md_safe("A~E와 1~5") == "A\\~E와 1\\~5" and md_safe("물결 없음") == "물결 없음"


def test_page8_sends_escaped_tilde_and_own_footer(ltc):
    at = run8()
    note = "요양원 등급(A~E, 건보공단)과 요양병원 등급(1~5, 심평원)은 서로 다른 평가입니다."
    cap = [c.value for c in at.caption]
    assert note.replace("~", "\\~") in cap and note not in cap
    assert "요양원 등급은 건보공단 장기요양기관 평가, 요양병원 등급은 심평원 요양병원 적정성평가 결과입니다." in cap
    assert not any("품질 점수" in c for c in cap)          # 병원용 안내는 이 화면에 맞지 않는다
    assert all(isinstance(v, str) for v in at.dataframe[0].value["평가연도"])
    assert [m.label for m in at.metric][:5] == ["고령천명당 정원", "입소시설", "입소 정원", "A등급 정원", "평가없음 정원"]


def test_scenario_caption_escapes_tilde(sample_db):
    at = AppTest.from_file(str(ROOT / "앱" / "pages" / "6_시연_시나리오.py")).run(timeout=60)
    cap = [c.value for c in at.caption if "A\\~E" in c.value or "A~E" in c.value]
    assert cap and all("A\\~E" in c and "A~E" not in c.replace("A\\~E", "") for c in cap)
