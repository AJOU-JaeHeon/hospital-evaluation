"""보건복지부 2026년 10월 퇴원환자 연계 협약 명단의 대전광역시 '시 일괄' 항목."""
from 앱.문구 import DISCHARGE_ROSTER_URL

# 공식 명단의 병원명과 주소를 심평원 수집판과 대조한 기관 키다.
# 원동요양병원의 지번 표기는 동구청 의료기관 목록의 도로명 주소로 확인했다.
# https://donggu.go.kr/dg/kor/contents/194
DAEJEON_REFERRAL_HOSPITALS = frozenset({
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ3OSQyNjEwMDIjNjEjJDEjJDgjJDgz",  # 충남대학교병원 · 문화로 282
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ5OSQzNjE0ODEjNjEjJDEjJDQjJDgz",  # 건양대학교병원 · 관저동로 158
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ3OSQzNjE0ODEjNDEjJDEjJDgjJDgz",  # 대전을지대학교병원 · 둔산서로 95
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ3OSQyNjE4MzIjNTEjJDEjJDIjJDgz",  # 가톨릭대학교대전성모병원 · 대흥로 64
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ5OSQ0NjE0ODEjODEjJDEjJDIjJDgz",  # 유성선병원 · 북유성대로 93
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ3OSQ0NjEwMDIjNDEjJDEjJDgjJDgz",  # 대전선병원 · 목중로 29
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ5OSQyNjE4MzIjNzEjJDEjJDgjJDgz",  # 대전보훈병원 · 대청로82번길 147
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQyIyQzIyQwMCQyNjEyMjIjNjEjJDEjJDgjJDgz",  # 근로복지공단대전병원 · 계족로 637
    "JDQ4MTYyMiM2MSMkMSMkMiMkOTkkMzgxMzUxIzIxIyQxIyQ1IyQ5OSQyNjEyMjIjNTEjJDEjJDIjJDgz",  # 대전재활병원 · 문화원로146번길 7-24
    "JDQ4MTYyMiM2MSMkMSMkMiMkOTkkNTgxMzUxIzExIyQxIyQzIyQ5OSQyNjEyMjIjNzEjJDEjJDgjJDgz",  # 한남요양병원 · 한밭대로 1150
    "JDQ4MTYyMiM2MSMkMSMkMiMkOTkkNTgxMzUxIzExIyQxIyQ3IyQ4OSQzNjEwMDIjNDEjJDEjJDgjJDgz",  # 보니파시오요양병원 · 덕암로 225
    "JDQ4MTYyMiM2MSMkMSMkMiMkOTkkNTgxMzUxIzExIyQxIyQ3IyQ5MiQyNjEwMDIjNDEjJDEjJDgjJDgz",  # 그린요양병원 · 옥천로176번길 15-4
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ2MiQyNjE4MzIjNDEjJDEjJDgjJDgz",  # 대전한국병원 · 동서대로 1672
    "JDQ4MTYyMiM2MSMkMSMkMiMkODkkMzgxMzUxIzExIyQxIyQzIyQ2MiQzNjE0ODEjNDEjJDEjJDQjJDgz",  # 대청병원 · 계백로 1322
    "JDQ4MTYyMiM2MSMkMSMkMiMkOTkkMzgxMzUxIzIxIyQxIyQ1IyQ3OSQyNjEyMjIjODEjJDEjJDIjJDgz",  # 마라톤정형외과병원 · 둔산남로 87
    "JDQ4MTYyMiM2MSMkMSMkMiMkOTkkNTgxMzUxIzExIyQxIyQzIyQ2MiQzNjEwMDIjNjEjJDEjJDgjJDgz",  # 원동요양병원 · 대전로 742
})

DAEJEON_REFERRAL = {
    "지자체": "대전광역시",
    "기준월": "2026년 10월",
    "출처": DISCHARGE_ROSTER_URL,
}
