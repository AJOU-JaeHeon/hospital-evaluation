"""대전 시범 병원의 공식 초진 안내. 병원키는 심평원 수집판과 공식 주소를 대조했다."""

FIRST_VISIT_GUIDES = {
    # 건양대학교병원 · 대전 서구 관저동로 158
    # https://www.kyuh.ac.kr/main/sub03_0202.do
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ5OSQzNjE0ODEjNjEjJDEjJDQjJDgz": {
        "확인일": "2026-12-05",
        "예약전화": {"창구": "예약상담센터", "번호": "1577-3330"},
        "외래예약": {
            "제목": "외래 예약 안내",
            "주소": "https://www.kyuh.ac.kr/main/sub02_0102.do",
            "방법": "예약상담센터에서 전화로 진료 예약을 돕습니다. 온라인 예약은 병원 홈페이지 회원 가입 후 이용할 수 있습니다.",
        },
        "암진료": {
            "제목": "암 초진 상담 신청",
            "주소": "https://m.kyuh.ac.kr/prog/cancerResve/form.do",
            "방법": "암 진단 후 이 병원에 처음 방문하는 분이 연락처를 남기면 병원 상담원이 전화로 예약을 돕습니다.",
        },
        "준비서류": [
            "신분증",
            "진료의뢰서 원본(보험 적용에 필요한 경우). 적용 대상과 예외는 병원에 확인해 주세요.",
        ],
        "서류출처": [
            {"제목": "외래 접수 안내", "주소": "https://m.kyuh.ac.kr/main/sub01_0501.do"},
            {"제목": "진료의뢰서 안내", "주소": "https://www.kyuh.ac.kr/main/sub01_10.do"},
        ],
    },
    # 대전을지대학교병원 · 대전 서구 둔산서로 95
    # https://emc.ac.kr/info/info_pg05.jsp
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ3OSQzNjE0ODEjNDEjJDEjJDgjJDgz": {
        "확인일": "2026-12-05",
        "예약전화": {"창구": "통합콜센터", "번호": "1899-0001"},
        "외래예약": {
            "제목": "첫 방문 상담 신청",
            "주소": "https://www.emc.ac.kr/reservation/reservation_pg02.jsp",
            "방법": "전화로 진료 예약을 문의할 수 있습니다. 온라인으로 상담을 신청하면 병원 상담원이 전화로 예약을 돕습니다.",
        },
        "준비서류": [
            "신분증과 건강보험증",
            "방문 방식과 보험 유형에 따라 진료의뢰서나 진료예약증이 필요한지 병원에 확인해 주세요.",
        ],
        "서류출처": [
            {"제목": "외래 접수 안내", "주소": "https://www.emc.ac.kr/clinic/clinic_pg08_01.jsp"},
        ],
    },
}
