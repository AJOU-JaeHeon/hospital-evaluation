"""위암 2주기 1차 전국 집계와 KLASS-02 기관 연결 확인 표본."""

항목코드 = "13"
_REPORT = "https://www.hira.or.kr/cms/open/04/04/12/2024_9.pdf"
_NATIONAL = {
    "평가주기": 2,
    "평가차수": 1,
    "진료시작일": "2022-07-01",
    "진료종료일": "2023-06-30",
    "평가안내URL": "https://www.hira.or.kr/ra/eval/asmInfo.do?evlCd=24&pgmid=HIRAA030004000000",
    # 전체 행의 공시 비율과 평가대상 건수. 기관별 비율이나 분자로 바꾸지 않는다.
    "지표": (
        {
            "지표명": "내시경 절제술 치료 내용 기록 충실률",
            "전국공시비율": 98.4,
            "평가기관수": 141,
            "대상건수": 4033,
            "분자정의": "내시경 절제술의 치료 내용을 충실하게 기록한 환자 수",
            "분모정의": "내시경 절제술을 받은 위암 환자 수",
            "제외조건": "시술 도중 중단한 환자 제외",
            "공시출처URL": _REPORT + "#page=21",
            "정의출처URL": _REPORT + "#page=41",
        },
        {
            "지표명": "불완전 내시경 절제술 후 추가 위절제술 실시율",
            "전국공시비율": 95.0,
            "평가기관수": 86,
            "대상건수": 498,
            "분자정의": "추가 위절제술을 받은 적격 환자 수",
            "분모정의": "내시경 절제술 후 추가 위절제술이 필요한 환자 수",
            "제외조건": "내시경 절제술 합병증으로 위절제술을 받은 환자 제외",
            "공시출처URL": _REPORT + "#page=21",
            "정의출처URL": _REPORT + "#page=41",
        },
        {
            "지표명": "수술 후 8주 이내 권고 보조항암화학요법 실시율",
            "전국공시비율": 94.8,
            "평가기관수": 115,
            "대상건수": 949,
            "분자정의": "수술 후 8주 이내 첫 권고 보조항암화학요법을 받은 환자 수",
            "분모정의": "위암 Ⅱ~Ⅲ기로 위절제술을 받은 적격 환자 수",
            "제외조건": "전원, 선행 항암, 수술 후 방사선 치료, 환자 요인 및 임상시험 등 보고서 기준 적용",
            "공시출처URL": _REPORT + "#page=22",
            "정의출처URL": _REPORT + "#page=42",
        },
    ),
}

_TRIAL = {
    "시험명": "KLASS-02",
    "등록번호": "NCT01456598",
}
_PAPERS = (
    {
        "PMID": "30829698", "연도": 2019, "결과범위": "수술 후 단기 결과",
        "연결출처URL": "https://klass.or.kr/trial/sub02.html",
    },
    {
        "PMID": "32816629", "연도": 2020, "결과범위": "3년 추적 결과",
        "연결출처URL": "https://pubmed.ncbi.nlm.nih.gov/32816629/",
    },
    {
        "PMID": "35857305", "연도": 2022, "결과범위": "5년 추적 결과",
        "연결출처URL": "https://pubmed.ncbi.nlm.nih.gov/35857305/",
    },
)

# 등록의 참여 장소와 PubMed 논문의 소속은 따로 확인했다. 병원명은 DB의 기관키와 대조한다.
_SITES = {
    "JDQ4MTYyMiM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQ2MiQzNjE4MzIjNTEjJDEjJDYjJDgz": (
        "아주대학교병원", "Ajou University Hospital", {"30829698"}, "아주대학교 의과대학",
    ),
    "JDQ4MTYyMiM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQwMyQyNjEwMDIjNTEjJDEjJDYjJDgz": (
        "분당서울대학교병원", "Seoul National University Bundang Hospital",
        {"30829698", "32816629", "35857305"}, None,
    ),
}


def gastric_evidence(hospital, assessments):
    if not any(row["항목코드"] == 항목코드 for row in assessments):
        return None
    result = {"전국": _NATIONAL}
    site = _SITES.get(hospital["병원키"])
    if site is not None and site[0] == hospital["병원명"]:
        name, registered_site, confirmed_pmids, school = site
        papers = [
            {**paper, "기관소속": name if paper["PMID"] in confirmed_pmids else school,
             "병원소속확인": paper["PMID"] in confirmed_pmids}
            for paper in _PAPERS
        ]
        result["연구"] = {
            "확인일": "2026-12-06",
            "출판시작연도": 2019,
            "출판종료연도": 2022,
            "시험": {**_TRIAL, "등록기관명": registered_site},
            "논문": papers,
            "병원소속확인논문수": sum(paper["병원소속확인"] for paper in papers),
        }
    return result
