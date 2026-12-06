"""위암 전국 집계와 등록 연구가 병원별 성과 수치로 전달되지 않는지 확인한다."""

from db import execute
from 앱.위암근거 import gastric_evidence
from 웹.api import hospital


def test_report_metrics_return_national_counts_only(sample_db):
    assert "위암근거" not in hospital("A", sample_db)
    execute(sample_db, "INSERT INTO 병원_평가 (병원키, 항목코드, 결과구분, 등급) VALUES ('A', '13', '등급', 1)")
    evidence = hospital("A", sample_db)["위암근거"]
    assert set(evidence) == {"전국"}
    national = evidence["전국"]
    assert (national["진료시작일"], national["진료종료일"]) == ("2022-07-01", "2023-06-30")
    assert [(m["전국공시비율"], m["평가기관수"], m["대상건수"]) for m in national["지표"]] == [
        (98.4, 141, 4033), (95.0, 86, 498), (94.8, 115, 949),
    ]
    assert all("공시비율" not in m for m in national["지표"])


def test_one_registered_trial_can_link_multiple_papers_without_assigning_school_to_hospital():
    assessments = [{"항목코드": "13"}]
    ajou = {
        "병원키": "JDQ4MTYyMiM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQ2MiQzNjE4MzIjNTEjJDEjJDYjJDgz",
        "병원명": "아주대학교병원",
    }
    bundang = {
        "병원키": "JDQ4MTYyMiM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQwMyQyNjEwMDIjNTEjJDEjJDYjJDgz",
        "병원명": "분당서울대학교병원",
    }
    for institution, count in ((ajou, 1), (bundang, 3)):
        result = gastric_evidence(institution, assessments)["연구"]
        assert result["시험"]["등록번호"] == "NCT01456598"
        assert [paper["PMID"] for paper in result["논문"]] == ["30829698", "32816629", "35857305"]
        assert result["병원소속확인논문수"] == count
    assert gastric_evidence(ajou | {"병원명": "다른 병원"}, assessments).get("연구") is None
