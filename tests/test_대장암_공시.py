"""대장암 자료판의 적재와 공시 결과. 시험 입력은 hospital_test의 기관만 쓴다."""

import csv

import pytest

from db import execute, query
from 웹.api import hospital
from 적재 import 대장암_공시_적재 as pilot


def _write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=sorted(pilot.FIELDS))
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture
def pilot_rows():
    rows = []
    for (code, definition), value, benchmark in zip(pilot.METRICS.items(), ("100", "91.7", "0"), ("96.1", "94.0", "")):
        rows.append({
            "확인일": "2026-12-05",
            "기관명": "A",
            "암호화 요양기호": "A",
            "기관키 일치": "확인",
            "공개 항목 코드": "17",
            "확인 대상 평가 차수": "2주기 1차",
            "평가 대상 시작일": "2022-07-01",
            "평가 대상 종료일": "2023-06-30",
            "기관 상세 확인 연도": "2022",
            "공식 등급": "1등급",
            "지표 코드": code,
            "지표명": definition[0],
            "결장암·직장암 구분": "대장암 통합 범위로 공개",
            "기관 공개비율 (%)": value,
            "전체병원 공개비율 (%)": benchmark,
            "예측재입원율 95% 신뢰구간 상한 (%)": "4.38" if code == "LIC3302" else "",
            "공개 상태": "공식 기관 비율 공개",
            "출처": "https://www.hira.or.kr/ra/hosp/hospInfoAjax.do?ykiho=A&evlCd=17&pageType=EvlDtl&grd=1",
        })
    return rows


def test_replay_conflict_and_public_values(sample_db, tmp_path, pilot_rows):
    path = _write_csv(tmp_path / "panel.csv", pilot_rows)
    assert pilot.load_pilot(sample_db, path) == {
        "같은원본": False, "공개기관수": 1, "지표수": 3, "등급제외기관": [],
    }
    assert pilot.load_pilot(sample_db, path)["같은원본"] is True
    pilot_rows[0]["기관 공개비율 (%)"] = "99"
    with pytest.raises(ValueError, match="같은 자료판 번호의 원본이 다릅니다"):
        pilot.load_pilot(sample_db, _write_csv(path, pilot_rows))

    disclosure = hospital("A", sample_db)["대장암공시"]
    assert (disclosure["진료시작일"], disclosure["진료종료일"]) == ("2022-07-01", "2023-06-30")
    assert disclosure["차수등급"] == 1
    assert disclosure["기관원문URL"] == pilot_rows[0]["출처"]
    rows = {row["지표코드"]: row for row in disclosure["지표"]}
    assert rows["LIC2207"]["공시비율"] == 100
    assert rows["LIC2207"]["전체병원기준비율"] == 96.1
    assert rows["LIC2213"]["전체병원기준비율"] == 94.0
    assert rows["LIC3302"]["공시비율"] == 0
    assert rows["LIC3302"]["전체병원기준비율"] is None
    assert rows["LIC3302"]["예측재입원율상한"] == 4.38
    assert rows["LIC3302"]["정의출처URL"].endswith("#page=36")
    assert query(sample_db, "SELECT COUNT(*) AS n FROM 병원_공시지표")[0]["n"] == 3


def test_exclusion_and_unchecked_hospital_keep_nulls(sample_db, tmp_path, pilot_rows):
    execute(sample_db, "UPDATE 병원_평가 SET 결과구분='등급제외', 등급=NULL WHERE 병원키='S' AND 항목코드='12'")
    excluded = [row | {
        "기관명": "S", "암호화 요양기호": "S", "공식 등급": "등급제외", "기관 상세 확인 연도": "",
        "기관 공개비율 (%)": "", "전체병원 공개비율 (%)": "", "예측재입원율 95% 신뢰구간 상한 (%)": "",
        "공개 상태": "등급제외 · 상세 미제공", "출처": pilot.GUIDE,
    } for row in pilot_rows]
    path = _write_csv(tmp_path / "panel.csv", pilot_rows + excluded)
    assert pilot.load_pilot(sample_db, path)["등급제외기관"] == ["S"]
    for key, status in (("S", "등급제외"), ("P", "등급")):
        disclosure = hospital(key, sample_db)["대장암공시"]
        assert disclosure["기존결과"] == status
        assert disclosure["차수결과"] is None and disclosure["기관원문URL"] is None
        assert all(row["공시비율"] is None for row in disclosure["지표"])
    assert "대장암공시" not in hospital("B", sample_db)
    assert query(sample_db, "SELECT COUNT(*) AS n FROM 병원_공시평가")[0]["n"] == 1


@pytest.mark.parametrize(("field", "value", "error"), [
    ("기관 상세 확인 연도", "2023", "상세 차수"),
    ("기관 공개비율 (%)", "100.1", "0~100"),
    ("전체병원 공개비율 (%)", "100", "전체병원 기준"),
    ("출처", "https://www.hira.or.kr/ra/hosp/hospInfoAjax.do?ykiho=B", "심평원 상세 출처"),
])
def test_bad_public_input(field, value, error, tmp_path, pilot_rows):
    targets = pilot_rows if field == "출처" else pilot_rows[:1]
    for row in targets:
        row[field] = value
    with pytest.raises(ValueError, match=error):
        pilot.read_pilot(_write_csv(tmp_path / "bad.csv", pilot_rows))


def test_incomplete_and_duplicate_metrics(tmp_path, pilot_rows):
    path = tmp_path / "bad.csv"
    with pytest.raises(ValueError, match="지표가 누락"):
        pilot.read_pilot(_write_csv(path, pilot_rows[:-1]))
    with pytest.raises(ValueError, match="중복된 기관별 지표"):
        pilot.read_pilot(_write_csv(path, pilot_rows + pilot_rows[:1]))


def test_different_institution_is_rejected(sample_db, tmp_path, pilot_rows):
    for row in pilot_rows:
        row["기관명"] = "다른 기관"
    with pytest.raises(ValueError, match="기관명 불일치"):
        pilot.load_pilot(sample_db, _write_csv(tmp_path / "bad.csv", pilot_rows))
    assert "대장암공시" not in hospital("A", sample_db)


def test_failed_verification_rolls_back_entire_panel(sample_db, tmp_path, pilot_rows, monkeypatch):
    path = _write_csv(tmp_path / "panel.csv", pilot_rows)

    def fail_after_insert(cur, data):
        raise ValueError("시험 검증 실패")

    with monkeypatch.context() as patch:
        patch.setattr(pilot, "_verify_panel", fail_after_insert)
        with pytest.raises(ValueError, match="시험 검증 실패"):
            pilot.load_pilot(sample_db, path)
    assert query(sample_db, "SELECT COUNT(*) AS n FROM 평가_공시자료판")[0]["n"] == 0
    assert query(sample_db, "SELECT COUNT(*) AS n FROM 병원_공시지표")[0]["n"] == 0
    assert pilot.load_pilot(sample_db, path)["같은원본"] is False
