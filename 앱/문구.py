"""화면 안내 문구. Streamlit을 부르지 않는 순수 파이썬이라 웹 화면도 같은 글자를 쓴다."""

PATIENT_EXPERIENCE_URL = "https://www.hira.or.kr/ra/eval/asmInfo.do?evlCd=30&pgmid=HIRAA030004000000"
NONCOVERED_FEE_URL = "https://www.hira.or.kr/npay/index.do"
HOSPITAL_RECORDS_URL = "https://www.data.go.kr/data/15051059/fileData.do"
HOSPITAL_GRADES_URL = "https://www.data.go.kr/data/15094093/openapi.do"
HOSPITAL_RECORDS_DATE = "2026년 9월 30일 기준"
HOSPITAL_GRADES_DATE = "2026년 11월 3일 수집"

DISCLAIMER = "등급은 심평원 적정성 평가(과정 지표 중심) 결과이며, 품질 점수는 이 등급들을 요약한 참고 지표입니다."
NO_SCORE = "품질 점수는 종합병원급(상급종합·종합병원)만 산출합니다"
SCORE_LABEL = "품질 점수(참고 지표, 단위 없음)"
SOURCE_NOTICE = "본 저작물은 '건강보험심사평가원'에서 2026년 작성하여 공공누리 제1유형으로 개방한 '질병 소분류(3단 상병) 통계'를 이용하였으며, 해당 저작물은 '건강보험심사평가원 보건의료빅데이터개방시스템(opendata.hira.or.kr)'에서 무료로 내려받을 수 있습니다."
NO_RESULT = "조건에 맞는 병원이 없습니다"
ELDERLY_BASIS_NOTE = "고령 인구는 2026년 10월 주민등록 기준입니다. 총인구는 2026년 9월 기준입니다."

GRADE_DIFF_NOTE = "요양원 등급(A~E, 건보공단)과 요양병원 등급(1~5, 심평원)은 서로 다른 평가입니다."
VACANCY_NOTE = "빈자리는 기관에 문의하세요. 등급은 표시한 해의 평가입니다."

# 퇴원 후 돌봄에서 쓰는 공개 안내와 출처.
DISCHARGE_PATH = "/부모님?care=discharge"
DISCHARGE_TITLE = "퇴원 후 돌봄"
DISCHARGE_INTRO = "퇴원팀과 상의한 돌봄 유형과 돌봄을 받을 지역을 고르세요."
DISCHARGE_ROSTER_URL = "https://www.mohw.go.kr/board.es?act=view&bid=0070&list_no=1492477&mid=a60301000000"
DISCHARGE_GUIDE_URL = "https://www.mohw.go.kr/menu.es?mid=a60200000000"
DISCHARGE_CONTACTS_URL = "https://www.mohw.go.kr/menu.es?mid=a60302000000"
LTC_BENEFITS_URL = "https://www.nhis.or.kr/static/html/wbda/c/wbdac04.html"
REGIONAL_CARE_PATH = "/지역돌봄"
REGIONAL_CARE_TITLE = "지역 의료·돌봄 비교"
NO_RECORD = "이 기관의 평가 기록을 찾지 못했습니다(기관 재지정 등으로 기관 기호가 바뀌면 이전 평가가 이어지지 않습니다)"
CYCLE_NOTE = "평가 지표는 주기마다 다릅니다"
OLD_CYCLE = "이전 주기 평가"
SISI_NOTE = "정기평가와 기준이 다릅니다"
NO_LTC = "이 시군구에는 요양원이 없습니다"
UNKNOWN_MATCH = "이 시도에는 시군구를 확인하지 못한 기관이 있어, 이 시군구에 요양원이 있는지 알 수 없습니다."
UNKNOWN_CODE = "이 시군구는 기관을 연결할 행정기관코드가 없어 요양원을 찾지 못했습니다. 요양원이 없다는 뜻이 아닙니다."
DEMENTIA_NOTE = "입소 정원에 치매전담실 정원은 넣지 않았습니다."
SOURCE_NOTE = "요양원 등급은 건보공단 장기요양기관 평가, 요양병원 등급은 심평원 요양병원 적정성평가 결과입니다."
# 차이 설명: 사용자가 2026-12-01에 승인한 후보 1·3·4번(Task 28 Step 3). 문장과 출처를 바꾸지 않는다.
DIFF_SENTENCES = [
    ("노인요양시설은 치매·중풍 등 노인성질환 등으로 심신에 상당한 장애가 발생하여 도움을 필요로 하는 노인을 입소시키는 시설이다.",
     "노인복지법 제34조제1항(노인의료복지시설)"),
    ("요양병원은 의료법상 병원급 의료기관의 하나로, 의사·치과의사 또는 한의사가 주로 입원환자를 대상으로 의료행위를 하는 곳이다.",
     "의료법 제3조제2항제3호 라목"),
    ("노인장기요양보험의 시설급여는 장기요양기관에 장기간 입소한 수급자에게 신체활동 지원 및 심신기능의 유지·향상을 위한 교육·훈련 등을 제공하는 급여이다.",
     "노인장기요양보험법 제23조제1항제2호"),
]

MODEL_VALUE_TITLE = "이 프로젝트가 만든 값"  # 화면 3 오른쪽 칸 제목
MODEL_VALUE_NOTE = "원본에는 이 값이 없습니다. 등급표에서 계산했습니다"

# 웹 화면의 위치 안내(설계 5절 4)
LOCATION_NOTICE = "내 위치는 검색에만 쓰고 저장하지 않습니다."
MAP_TILE_NOTICE = "지도를 열면 지도 제공자(OpenFreeMap)가 화면에 표시된 지역을 알 수 있습니다."
MAP_FAILED = "지도를 불러오지 못해 목록으로 보여 줍니다. 병원 카드의 ‘카카오맵에서 보기’로 위치를 확인하세요."
GEMINI_DATA_NOTICE = "무료 서비스에서는 입력과 답변이 Google 제품 개선에 쓰이며 사람이 검토할 수 있습니다."
GEMINI_EXPLAIN_NOTICE = (
    "AI 설명을 요청하면 이 기관의 공개 평가 자료와 계산 지표를 Google Gemini에 보냅니다. "
    "내 위치와 관심 목록은 보내지 않습니다. " + GEMINI_DATA_NOTICE
)
LOCATION_BASIS = "{이름} 기준입니다. 다른 시군구 고르기"
LOCATION_FAR = "가장 가까운 병원도 {거리} km 떨어져 있습니다. 시군구를 직접 골라 주세요"

# 화면 8(부모님 모실 곳)에서 쓰는 나머지 안내. 웹 화면도 여기서 가져간다.
NO_GRADED_LTC_HOSPITAL = "이 시군구에는 등급을 받은 요양병원이 없습니다"
NO_LTC_SUPPLY = "요양원 없음: 이 시군구에는 입소시설(요양원)이 없어 공급 지표를 내지 않습니다"
LTC_HISTORY_NOTE = "등급 이력은 그 해 기준으로 받은 등급의 나열이고, 총점은 주기 사이에서 비교하지 않습니다."
LTC_RATIO_NOTE = "인력 비율은 입소 정원을 인원으로 나눈 값이고, 없으면 —로 보입니다."
SUPPLY_MEDIAN_NOTE = "중앙값은 요양원이 있고 시군구를 모두 확인한 시도의 시군구 {개수}곳으로 셉니다."
SUPPLY_A_RATIO_NOTE = "A등급 정원 비율은 2025년 평가를 받은 기관의 정원만 분모로 씁니다."
SUPPLY_UNMATCHED_NOTE = "이 시도에는 시군구를 확인하지 못한 기관이 있어, 이 시군구 값에 들어가지 않은 정원이 있을 수 있습니다."
