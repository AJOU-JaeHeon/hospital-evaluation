"""병원이 기관명을 명시해 발표한 심평원 제5차 입원 환자경험평가 표본."""

_PATIENT_EXPERIENCE = {
    "JDQ4MTAxMiM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQ4MiQyNjE0ODEjODEjJDEjJDIjJDgz": (
        "인제대학교 해운대백병원", 96.32, "https://www.paik.ac.kr/haeundae/user/bbs/BMSR00040/view.do?boardId=32323&menuNo=500061", None,
    ),
    "JDQ4MTg4MSM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQwMyQyNjEwMDIjODEjJDEjJDIjJDgz": (
        "인제대학교 상계백병원", 90.21, "https://www.paik.ac.kr/sanggye/user/bbs/BMSR00040/view.do?boardId=32280&menuNo=700025", None,
    ),
    "JDQ4MTYyMiM4MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQ4OSQzNjE0ODEjODEjJDEjJDYjJDgz": (
        "영남대학교병원", 95.49, "https://www.yumc.ac.kr/bbs/view.do?bbsId=news2&wr_id=2017", 4,
    ),
    "JDQ4MTYyMiM4MSMkMSMkNCMkODkkMzgxMzUxIzExIyQxIyQzIyQ3MiQyNjEyMjIjNjEjJDEjJDQjJDgz": (
        "학교법인성균관대학삼성창원병원", 94.05, "https://www.skkumed.ac.kr/community_news_w.asp?bcode=news&number=491", 8,
    ),
}


def patient_experience(hospital):
    entry = _PATIENT_EXPERIENCE.get(hospital["병원키"])
    if not entry or hospital["병원명"] != entry[0]:
        return None
    _, score, source, rank = entry
    result = {"차수": "2025년 5차", "공개일": "2026-07-31", "종합점수": score, "등급": 1, "발표": source}
    if rank is not None:
        result["공개순위"] = {"종별": "상급종합병원", "순위": rank, "기관수": 47}
    return result
