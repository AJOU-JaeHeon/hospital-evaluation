from 설계.참여판정 import is_total
from 설계.draw_chen import build_chen

def test_is_total():
    assert is_total(["a", "b"], ["a", "b", "b"]) == "필수"
    assert is_total(["a", "b"], ["a"]) == "선택"

ENT = [{"명사": "시군구", "분류": "개체", "소속": "시군구", "속성명": "시군구"},
       {"명사": "시군구코드", "분류": "키속성", "소속": "시군구", "속성명": "시군구코드"},
       {"명사": "인구", "분류": "개체", "소속": "인구", "속성명": "인구"},
       {"명사": "통계연월", "분류": "키속성", "소속": "인구", "속성명": "통계연월"}]
REL = [{"관계명": "집계", "개체1": "시군구", "개체2": "인구", "대응수": "1:n",
        "개체1참여": "선택", "개체2참여": "필수", "관계속성": "", "약한개체관계": "Y"}]

def test_build_chen_notation():
    src = build_chen(ENT, REL).source
    assert "shape=diamond" in src and "<U>시군구코드</U>" in src
    assert src.count("peripheries=2") == 2          # 약한 개체 인구 + 식별 관계 집계
    assert "black:white:black" in src               # 인구 쪽 필수 참여 이중선

def test_same_attribute_name_drawn_twice_and_derived_dashed():
    ent = ENT + [{"명사": "연도", "분류": "속성", "소속": "시군구", "속성명": "연도", "비고": ""},
                 {"명사": "연도", "분류": "속성", "소속": "인구", "속성명": "연도", "비고": "유도"}]
    src = build_chen(ent, REL).source
    assert src.count("shape=ellipse") == 4      # 키 2 + 이름이 같은 속성 2
    assert src.count("style=dashed") == 1       # 유도 속성

def test_build_chen_only_draws_outside_entity_as_name_box():
    src = build_chen(ENT, REL, only={"인구"}).source
    assert "통계연월" in src and "시군구코드" not in src
    assert src.count("shape=box") == 2
