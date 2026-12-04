"""Task 34: 웹 골격(안내 문구 모듈, /api/health)."""
import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent

# 이동 전 값을 git에서 읽지 않고, 구현계획 전역 제약의 화면 문구 목록과
# 기존 시험(test_앱.py, test_앱_출처.py, test_모델보이기.py)이 단언하는 글자로 적어 둔다.
EXPECTED = {
    'DISCLAIMER': '등급은 심평원 적정성 평가(과정 지표 중심) 결과이며, 품질 점수는 이 등급들을 요약한 참고 지표입니다.',
    'NO_SCORE': '품질 점수는 종합병원급(상급종합·종합병원)만 산출합니다',
    'SCORE_LABEL': '품질 점수(참고 지표, 단위 없음)',
    'NO_RESULT': '조건에 맞는 병원이 없습니다',
    'ELDERLY_BASIS_NOTE': '고령 인구는 2026년 10월 주민등록 기준입니다. 총인구는 2026년 9월 기준입니다.',
    'GRADE_DIFF_NOTE': '요양원 등급(A~E, 건보공단)과 요양병원 등급(1~5, 심평원)은 서로 다른 평가입니다.',
    'VACANCY_NOTE': '빈자리는 기관에 문의하세요. 등급은 표시한 해의 평가입니다.',
    'NO_RECORD': '이 기관의 평가 기록을 찾지 못했습니다(기관 재지정 등으로 기관 기호가 바뀌면 이전 평가가 이어지지 않습니다)',
    'CYCLE_NOTE': '평가 지표는 주기마다 다릅니다',
    'OLD_CYCLE': '이전 주기 평가',
    'SISI_NOTE': '정기평가와 기준이 다릅니다',
    'NO_LTC': '이 시군구에는 요양원이 없습니다',
    'UNKNOWN_MATCH': '이 시도에는 시군구를 확인하지 못한 기관이 있어, 이 시군구에 요양원이 있는지 알 수 없습니다.',
    'UNKNOWN_CODE': '이 시군구는 기관을 연결할 행정기관코드가 없어 요양원을 찾지 못했습니다. 요양원이 없다는 뜻이 아닙니다.',
    'DEMENTIA_NOTE': '입소 정원에 치매전담실 정원은 넣지 않았습니다.',
    'SOURCE_NOTE': '요양원 등급은 건보공단 장기요양기관 평가, 요양병원 등급은 심평원 요양병원 적정성평가 결과입니다.',
    'SOURCE_NOTICE': "본 저작물은 '건강보험심사평가원'에서 2026년 작성하여 공공누리 제1유형으로 개방한 '질병 소분류(3단 상병) 통계'를 이용하였으며, 해당 저작물은 '건강보험심사평가원 보건의료빅데이터개방시스템(opendata.hira.or.kr)'에서 무료로 내려받을 수 있습니다.",
    'DIFF_SENTENCES': [('노인요양시설은 치매·중풍 등 노인성질환 등으로 심신에 상당한 장애가 발생하여 도움을 필요로 하는 노인을 입소시키는 시설이다.', '노인복지법 제34조제1항(노인의료복지시설)'), ('요양병원은 의료법상 병원급 의료기관의 하나로, 의사·치과의사 또는 한의사가 주로 입원환자를 대상으로 의료행위를 하는 곳이다.', '의료법 제3조제2항제3호 라목'), ('노인장기요양보험의 시설급여는 장기요양기관에 장기간 입소한 수급자에게 신체활동 지원 및 심신기능의 유지·향상을 위한 교육·훈련 등을 제공하는 급여이다.', '노인장기요양보험법 제23조제1항제2호')],
    "MODEL_VALUE_TITLE": "이 프로젝트가 만든 값",
    "MODEL_VALUE_NOTE": "원본에는 이 값이 없습니다. 등급표에서 계산했습니다",
    "LOCATION_NOTICE": "내 위치는 검색에만 쓰고 저장하지 않습니다.",
    "MAP_TILE_NOTICE": "지도를 열면 지도 제공자(OpenFreeMap)가 화면에 표시된 지역을 알 수 있습니다.",
    "MAP_FAILED": "지도를 불러오지 못해 목록으로 보여 줍니다. 병원 카드의 ‘카카오맵에서 보기’로 위치를 확인하세요.",
    "LOCATION_BASIS": "{이름} 기준입니다. 다른 시군구 고르기",
    "LOCATION_FAR": "가장 가까운 병원도 {거리} km 떨어져 있습니다. 시군구를 직접 골라 주세요",
}

MOVED_FROM_PAGE8 = ("GRADE_DIFF_NOTE", "VACANCY_NOTE", "NO_RECORD", "CYCLE_NOTE", "OLD_CYCLE", "SISI_NOTE",
                    "NO_LTC", "UNKNOWN_MATCH", "UNKNOWN_CODE", "DEMENTIA_NOTE", "SOURCE_NOTE", "DIFF_SENTENCES")


def test_copy_module_has_no_streamlit():
    """앱/문구.py는 import가 하나도 없다. 앱.공통을 가져오면 streamlit이 딸려 오므로 그것도 막는다."""
    tree = ast.parse((ROOT / "앱" / "문구.py").read_text(encoding="utf-8"))
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert imports == []


def test_copy_constants_unchanged():
    from 앱 import 문구
    for name, want in EXPECTED.items():
        assert getattr(문구, name) == want, name


SCREEN8_EXTRA = {
    "NO_GRADED_LTC_HOSPITAL": "이 시군구에는 등급을 받은 요양병원이 없습니다",
    "NO_LTC_SUPPLY": "요양원 없음: 이 시군구에는 입소시설(요양원)이 없어 공급 지표를 내지 않습니다",
    "LTC_HISTORY_NOTE": "등급 이력은 그 해 기준으로 받은 등급의 나열이고, 총점은 주기 사이에서 비교하지 않습니다.",
    "LTC_RATIO_NOTE": "인력 비율은 입소 정원을 인원으로 나눈 값이고, 없으면 —로 보입니다.",
    "SUPPLY_MEDIAN_NOTE": "중앙값은 요양원이 있고 시군구를 모두 확인한 시도의 시군구 {개수}곳으로 셉니다.",
    "SUPPLY_A_RATIO_NOTE": "A등급 정원 비율은 2025년 평가를 받은 기관의 정원만 분모로 씁니다.",
    "SUPPLY_UNMATCHED_NOTE": "이 시도에는 시군구를 확인하지 못한 기관이 있어, 이 시군구 값에 들어가지 않은 정원이 있을 수 있습니다.",
}


def test_screen8_extra_copy_constants():
    """화면 8의 나머지 안내도 문구 모듈에 있고 글자가 같다. 화면 8은 따로 적지 않고 가져온다."""
    from 앱 import 문구
    for name, want in SCREEN8_EXTRA.items():
        assert getattr(문구, name) == want, name
    tree = ast.parse((ROOT / "앱" / "pages" / "8_부모님_모실_곳.py").read_text(encoding="utf-8"))
    imported = {a.name for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "앱.문구" for a in n.names}
    assert set(SCREEN8_EXTRA) <= imported


def test_old_places_reexport_same_names():
    """앱/공통.py가 같은 이름을 같은 값으로 내보내고, 화면 8은 상수를 따로 적지 않고 가져온다."""
    from 앱 import 공통, 문구
    for name in ("DISCLAIMER", "NO_SCORE", "SCORE_LABEL", "NO_RESULT", "ELDERLY_BASIS_NOTE", "SOURCE_NOTICE"):
        assert getattr(공통, name) == getattr(문구, name)
    tree = ast.parse((ROOT / "앱" / "pages" / "8_부모님_모실_곳.py").read_text(encoding="utf-8"))
    assigned = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    assert not assigned & set(MOVED_FROM_PAGE8)


@pytest.fixture
def client(sample_db):
    from 웹.main import app
    from 웹.의존 import get_db
    app.dependency_overrides[get_db] = lambda: sample_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_health_reports_db_failure():
    import pymysql
    from 웹.main import app
    from 웹.의존 import get_db

    def broken():
        raise pymysql.err.OperationalError(
            2003, "Can't connect to MySQL server on 'dbhost.example' (user=secretuser password=secretpw)")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken
    try:
        r = TestClient(app, raise_server_exceptions=False).get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 503
    for leak in ("dbhost", "secretuser", "secretpw", "password", "Traceback"):
        assert leak not in r.text


def test_get_db_connect_failure_is_db_unavailable_without_secrets(monkeypatch):
    import pymysql
    import 웹.의존 as 의존

    def fail(name):
        raise pymysql.err.OperationalError(2003, "host=dbhost.example user=secretuser")

    monkeypatch.setenv("DB_NAME", "hospital_test")
    monkeypatch.setattr(의존.db, "connect", fail)
    with pytest.raises(의존.DbUnavailable) as e:
        next(의존.get_db())
    assert "dbhost" not in str(e.value) and "secretuser" not in str(e.value)
    assert e.value.__cause__ is None and e.value.__suppress_context__


def test_unexpected_error_is_500_not_503(client):
    from 웹.main import app

    @app.get("/api/_boom")
    def boom():
        raise RuntimeError("버그")

    try:
        r = TestClient(app, raise_server_exceptions=False).get("/api/_boom")
    finally:
        app.router.routes[:] = [x for x in app.router.routes if getattr(x, "path", "") != "/api/_boom"]
    assert r.status_code == 500
    assert "데이터베이스" not in r.text


def test_get_db_opens_once_and_closes(monkeypatch):
    import 웹.의존 as 의존
    opened = []

    class Conn:
        closed = 0

        def close(self):
            self.closed += 1

    def fake_connect(name):
        opened.append(name)
        return Conn()

    monkeypatch.setenv("DB_NAME", "hospital_test")
    monkeypatch.setattr(의존.db, "connect", fake_connect)
    gen = 의존.get_db()
    conn = next(gen)
    assert opened == ["hospital_test"]
    with pytest.raises(StopIteration):
        next(gen)
    assert conn.closed == 1


def test_get_db_closes_even_when_route_raises(monkeypatch):
    import 웹.의존 as 의존

    class Conn:
        closed = 0

        def close(self):
            self.closed += 1

    conn = Conn()
    monkeypatch.setenv("DB_NAME", "hospital_test")
    monkeypatch.setattr(의존.db, "connect", lambda name: conn)
    gen = 의존.get_db()
    next(gen)
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("route failed"))
    assert conn.closed == 1
