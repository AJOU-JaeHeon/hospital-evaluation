"""읽기 전용 API. 응답은 조회 함수가 돌려주는 값을 JSON으로 바꾼 것이고 키 이름은 바꾸지 않는다.
경로 변수 이름은 Starlette가 영문자만 받아서 영문으로 쓴다.
/api/sggu/{시군구코드}/hospitals의 목록은 시군구 대표 위치에서 가까운 순이다. 다른 시군구의 병원이 섞일 수 있고,
없는 시군구 코드도 404가 아니라 200과 목록을 돌려준다. 행마다 거리_km와 주소가 있어 화면이 그 사실을 알릴 수 있다.
PyMySQL은 블로킹이라 경로 함수는 일반 def로 둔다(FastAPI가 스레드 풀에서 돌린다)."""
import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from 앱 import 질의
from 앱.공시지표 import colorectal_disclosure, 항목코드 as 대장암코드
from 앱.llm import Failure, LLMUnavailable
from 앱.문구 import NO_LTC
from 앱.설명 import explain_comparison, explain_hospital, explain_ltc
from 앱.위암근거 import gastric_evidence
from 앱.자연어 import answer_question
from 앱.첫진료 import FIRST_VISIT_GUIDES
from 앱.퇴원돌봄 import DAEJEON_REFERRAL, DAEJEON_REFERRAL_HOSPITALS
from 앱.지역공개자료 import care_contact, outpatient_flow
from 앱.서비스공시 import patient_experience
from 앱.통원 import NOT_CONFIGURED, TransitError, coordinate, round_trip
from 웹.의존 import get_db, get_reader_db, get_transit

router = APIRouter(prefix="/api")


@router.get("/items")
def items(conn=Depends(get_db)):
    return jsonable_encoder(질의.list_items(conn))


@router.get("/sido")
def sido(conn=Depends(get_db)):
    return jsonable_encoder(질의.list_sido(conn))


@router.get("/sido/{sido_code}/sggu")
def sggu(sido_code: str, conn=Depends(get_db)):
    return jsonable_encoder(질의.list_sggu(conn, sido_code))


@router.get("/sggu/{sggu_code}/hospitals")
def hospitals(sggu_code: str, item: str,
              radius: float | None = Query(None, gt=0, allow_inf_nan=False),
              scope: Literal["top", "all"] | None = None,
              conn=Depends(get_db)):
    """radius(km)는 없으면 전체, 있으면 0보다 큰 유한한 수. 화면이 쓰는 1·10·50·100에 묶지 않는다."""
    if scope is None:
        return jsonable_encoder(질의.find_top_hospitals(conn, item, sggu_code, radius))
    return jsonable_encoder(질의.web_hospital_candidates(conn, item, scope, radius, district=sggu_code))


@router.get("/hidden-hospitals")
def hidden_hospitals(conn=Depends(get_db), *,
                     item: Annotated[str | None, Query(pattern=r"^[0-9]{2}$")] = None,
                     sido: Annotated[str | None, Query(pattern=r"^[0-9]{6}$")] = None):
    if item is None:
        return jsonable_encoder(질의.hidden_hospitals(conn, limit=None))
    try:
        evidence = 질의.hidden_hospital_evidence(conn, item, sido)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return jsonable_encoder(evidence)


@router.get("/hospitals/{hospital_key}")
def hospital(hospital_key: str, conn=Depends(get_db)):
    detail = 질의.hospital_detail(conn, hospital_key)
    if detail["기본"] is None:
        raise HTTPException(status_code=404, detail="병원을 찾지 못했습니다")
    disclosure = colorectal_disclosure(conn, hospital_key, detail["평가"])
    if disclosure is not None:
        detail["대장암공시"] = disclosure
    gastric = gastric_evidence(detail["기본"], detail["평가"])
    if gastric is not None:
        detail["위암근거"] = gastric
    if hospital_key in FIRST_VISIT_GUIDES:
        detail["첫진료"] = FIRST_VISIT_GUIDES[hospital_key]
    if hospital_key in DAEJEON_REFERRAL_HOSPITALS:
        detail["퇴원연계"] = DAEJEON_REFERRAL
    experience = patient_experience(detail["기본"])
    if experience:
        detail["환자경험"] = experience
    return jsonable_encoder(detail)


@router.get("/sggu/{sggu_code}/ltc")
def ltc(sggu_code: str, conn=Depends(get_db)):
    supply = 질의.ltc_supply(conn, sggu_code)
    if supply is None:
        raise HTTPException(status_code=404, detail="시군구를 찾지 못했습니다")
    homes = 질의.ltc_in_sggu(conn, sggu_code)
    med, n = 질의.ltc_supply_median(conn)
    note = 질의.ltc_unknown_note(supply)
    if note is None and not homes:
        note = NO_LTC
    return jsonable_encoder({
        "요양원": homes,
        "요양병원": 질의.ltc_hospitals_in_sggu(conn, sggu_code),
        "공급": supply,
        "공급중앙값": {"값": med, "시군구수": n},
        "안내": note,
    })


LtcCode = Annotated[str, Query(pattern=r"^[0-9]{11}$")]


@router.get("/ltc-comparison")
def ltc_comparison(first: LtcCode, second: LtcCode, conn=Depends(get_db)):
    if first == second:
        raise HTTPException(status_code=422, detail="서로 다른 요양원을 골라 주세요")
    return jsonable_encoder(질의.ltc_compare_evidence(conn, first, second))


@router.get("/regional-care")
def regional_care(item: Annotated[str, Query(pattern=r"^[0-9]{2}$")], conn=Depends(get_db)):
    try:
        return jsonable_encoder(질의.web_regional_care(conn, item))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@router.get("/sggu/{sggu_code}/care-contact")
def care_contact_route(sggu_code: Annotated[str, Path(pattern=r"^[0-9]{6}$")]):
    return care_contact(sggu_code)


@router.get("/outpatient-flow")
def outpatient_flow_route():
    return outpatient_flow()


@router.get("/sggu/{sggu_code}/stroke-resources")
def local_stroke_resources(sggu_code: Annotated[str, Path(pattern=r"^[0-9]{6}$")], conn=Depends(get_db)):
    return jsonable_encoder(질의.local_stroke_resources(conn, sggu_code))


class _Point(BaseModel):
    """좌표는 POST 본문으로만 받는다. 범위를 벗어나거나 유한하지 않으면 422다."""
    model_config = ConfigDict(extra="ignore")
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)


class NearBody(_Point):
    항목코드: str
    반경_km: float | None = Field(None, gt=0, allow_inf_nan=False)
    범위: Literal["top", "all"] | None = None


@router.post("/near")
def near(body: NearBody, response: Response, conn=Depends(get_db)):
    """내 위치에서 가까운 1등급 병원 20곳. 거리_km는 그대로 돌려주고 멀다는 안내는 화면이 한다.
    좌표는 이 요청 안에서만 쓰고 저장하거나 기록하지 않는다."""
    if body.범위 is None:
        rows = 질의.find_top_hospitals_near(conn, body.항목코드, body.lat, body.lon, body.반경_km, limit=20)
    else:
        rows = 질의.web_hospital_candidates(
            conn, body.항목코드, body.범위, body.반경_km, point=(body.lat, body.lon))
    response.headers["Cache-Control"] = "no-store"
    # 조건에 맞는 병원이 가까우면 전체 병원의 최단 거리를 다시 계산할 필요가 없다.
    if not rows or rows[0]["거리_km"] >= 50:
        nearest = 질의.nearest_sggu(conn, body.lat, body.lon)
        if nearest is not None:
            response.headers["X-Nearest-Hospital-Km"] = str(nearest["거리_km"])
    return jsonable_encoder(rows)


@router.post("/near-sggu")
def near_sggu(body: _Point, conn=Depends(get_db)):
    found = 질의.nearest_sggu(conn, body.lat, body.lon)
    if found is None:
        raise HTTPException(status_code=404, detail="가까운 병원을 찾지 못했습니다")
    return jsonable_encoder(found)


class MatchesBody(BaseModel):
    항목코드: list[Annotated[str, StringConstraints(pattern=r"^[0-9]{2}$")]] = Field(min_length=2, max_length=5)
    시군구코드: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")] | None = None
    lat: float | None = Field(None, ge=-90, le=90, allow_inf_nan=False)
    lon: float | None = Field(None, ge=-180, le=180, allow_inf_nan=False)
    반경_km: float | None = Field(None, gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def check_selection(self):
        if len(set(self.항목코드)) != len(self.항목코드):
            raise ValueError("평가항목은 서로 달라야 합니다")
        supplied = (self.lat is not None, self.lon is not None)
        if supplied != ((False, False) if self.시군구코드 else (True, True)):
            raise ValueError("시군구 또는 위치를 하나만 골라 주세요")
        return self


@router.post("/hospital-matches")
def hospital_matches(body: MatchesBody, response: Response, conn=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    try:
        matches = 질의.web_hospital_matches(
            conn, body.항목코드, body.반경_km, district=body.시군구코드,
            point=None if body.시군구코드 else (body.lat, body.lon),
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return jsonable_encoder(matches)


@router.get("/transit/status")
def transit_status(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"설정됨": get_transit(request).configured}


class TransitOriginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    이름: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60,
                                          pattern=r"^[가-힣A-Za-z0-9 .·()\-]+(?:역|정류장|터미널)$")]


class TransitCompareBody(_Point):
    model_config = ConfigDict(extra="forbid")
    병원키: list[Annotated[str, StringConstraints(min_length=1, max_length=100)]] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def check_hospitals(self):
        if self.병원키[0] == self.병원키[1]:
            raise ValueError("서로 다른 병원 두 곳을 골라 주세요")
        return self


def transit_error(error):
    return JSONResponse({"message": str(error)}, status_code=error.status, headers={"Cache-Control": "no-store"})


@router.post("/transit/origins")
def transit_origins(body: TransitOriginBody, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return {"출발지": get_transit(request).stations(body.이름)}
    except TransitError as error:
        return transit_error(error)


@router.post("/transit/compare")
def transit_compare(body: TransitCompareBody, request: Request, response: Response, conn=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    provider = get_transit(request)
    if not provider.configured:
        return transit_error(TransitError(NOT_CONFIGURED, 503))
    hospitals = [질의.hospital_basic(conn, key) for key in body.병원키]
    if any(hospital is None for hospital in hospitals):
        raise HTTPException(status_code=404, detail="비교할 병원을 찾지 못했어요")
    result = []
    try:
        for hospital in hospitals:
            destination = coordinate(hospital["위도"], hospital["경도"])
            there, back = round_trip(provider, (body.lat, body.lon), destination)
            result.append({"병원키": hospital["병원키"], "가는길": there, "오는길": back})
    except TransitError as error:
        return transit_error(error)
    return {"조회시각": datetime.now(timezone.utc).isoformat(timespec="seconds"), "경로": result}


class ExplainHospitalBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    병원키: str = Field(min_length=1, max_length=100)


class ExplainLtcBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    기관코드: str = Field(min_length=1, max_length=11)


HospitalKey = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class ExplainComparisonBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    병원키: tuple[HospitalKey, HospitalKey]
    항목코드: str = Field(pattern=r"^[0-9]{2}$")


def _explained(request: Request, fn, conn, key):
    """app.state.llm이 있으면 그것을 쓰고(시험이 가짜로 바꾼다) 없으면 설명 함수의 기본 LLM을 쓴다.
    LLM을 쓸 수 없으면 503과 고정 문구만 돌려준다. 문장·키·오류 문구는 기록하지 않는다."""
    llm = getattr(request.app.state, "llm", None)
    try:
        result = fn(conn, key) if llm is None else fn(conn, key, llm=llm)
    except LLMUnavailable as error:
        return JSONResponse({"안내": error.reason.value}, status_code=503)
    if not result["ok"] and result["이유"] in {reason.value for reason in Failure}:
        return JSONResponse({"안내": result["이유"]}, status_code=503)
    return jsonable_encoder(result)


@router.post("/explain/hospital")
def explain_hospital_route(body: ExplainHospitalBody, request: Request, conn=Depends(get_db)):
    return _explained(request, explain_hospital, conn, body.병원키)


@router.post("/explain/ltc")
def explain_ltc_route(body: ExplainLtcBody, request: Request, conn=Depends(get_db)):
    return _explained(request, explain_ltc, conn, body.기관코드)


@router.post("/explain/comparison")
def explain_comparison_route(body: ExplainComparisonBody, request: Request, conn=Depends(get_db)):
    if body.병원키[0] == body.병원키[1]:
        raise HTTPException(status_code=422, detail="서로 다른 병원을 골라 주세요")
    return _explained(request, explain_comparison, conn, (body.병원키, body.항목코드))


class QuestionBody(BaseModel):
    질문: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    검색조건: bool = False


_COLON_CANCER = re.compile(r"대장\s*암")
_DISCLOSURE_METRIC = re.compile(r"공시|세부\s*(?:지표|항목)|림프절|재\s*입원|보조\s*항암")


@router.post("/ask")
def ask(body: QuestionBody, request: Request, response: Response,
        conn=Depends(get_db), reader=Depends(get_reader_db)):
    response.headers["Cache-Control"] = "no-store"
    try:
        result = answer_question(conn, reader, body.질문, llm=getattr(request.app.state, "llm", None),
                                 include_search=body.검색조건)
    except LLMUnavailable as error:
        return JSONResponse({"안내": error.reason.value}, status_code=503, headers={"Cache-Control": "no-store"})
    if "검색조건" in result:
        return {"ok": True, "검색조건": result["검색조건"]}
    if result["거절이유"]:
        return {"ok": False, "안내": "안전하게 조회할 수 없는 질문입니다. 조회할 지역이나 평가항목을 구체적으로 적어 주세요."}
    if result["실행오류"]:
        return {"ok": False, "안내": "검색 결과를 불러오지 못했습니다. 지역과 평가항목을 구체적으로 적어 다시 시도해 주세요."}
    answer = {"ok": True, "rows": result["rows"], "잘림": result["잘림"]}
    if body.검색조건 and _COLON_CANCER.search(body.질문) and _DISCLOSURE_METRIC.search(body.질문):
        answer["공시항목"] = 대장암코드
        # 세부 수치는 상세와 같은 공식 자료판에서 읽는다. 여기서는 후보 식별자만 제공한다.
        answer["rows"] = [
            {"병원키": row["병원키"], "병원명": row["병원명"]}
            for row in answer["rows"] if row.get("병원키") and row.get("병원명")
        ]
    return jsonable_encoder(answer)
