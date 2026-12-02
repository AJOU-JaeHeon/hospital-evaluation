"""읽기 전용 API. 응답은 앱/질의.py가 돌려주는 값을 JSON으로 바꾼 것이고 키 이름은 바꾸지 않는다.
경로 변수 이름은 Starlette가 영문자만 받아서 영문으로 쓴다.
/api/sggu/{시군구코드}/hospitals의 목록은 시군구 대표 위치에서 가까운 순이다. 다른 시군구의 병원이 섞일 수 있고,
없는 시군구 코드도 404가 아니라 200과 목록을 돌려준다. 행마다 거리_km와 주소가 있어 화면이 그 사실을 알릴 수 있다.
PyMySQL은 블로킹이라 경로 함수는 일반 def로 둔다(FastAPI가 스레드 풀에서 돌린다)."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from 앱 import 질의
from 앱.llm import Failure, LLMUnavailable
from 앱.문구 import NO_LTC
from 앱.설명 import explain_hospital, explain_ltc
from 웹.의존 import get_db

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
              conn=Depends(get_db)):
    """radius(km)는 없으면 전체, 있으면 0보다 큰 유한한 수. 화면이 쓰는 1·10·50·100에 묶지 않는다."""
    return jsonable_encoder(질의.find_top_hospitals(conn, item, sggu_code, radius))


@router.get("/hospitals/{hospital_key}")
def hospital(hospital_key: str, conn=Depends(get_db)):
    detail = 질의.hospital_detail(conn, hospital_key)
    if detail["기본"] is None:
        raise HTTPException(status_code=404, detail="병원을 찾지 못했습니다")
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


class _Point(BaseModel):
    """좌표는 POST 본문으로만 받는다. 범위를 벗어나거나 유한하지 않으면 422다."""
    model_config = ConfigDict(extra="ignore")
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)


class NearBody(_Point):
    항목코드: str
    반경_km: float | None = Field(None, gt=0, allow_inf_nan=False)


@router.post("/near")
def near(body: NearBody, response: Response, conn=Depends(get_db)):
    """내 위치에서 가까운 1등급 병원 20곳. 거리_km는 그대로 돌려주고 멀다는 안내는 화면이 한다.
    좌표는 이 요청 안에서만 쓰고 저장하거나 기록하지 않는다."""
    rows = 질의.find_top_hospitals_near(conn, body.항목코드, body.lat, body.lon, body.반경_km, limit=20)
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


class ExplainHospitalBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    병원키: str = Field(min_length=1, max_length=100)


class ExplainLtcBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    기관코드: str = Field(min_length=1, max_length=11)


def _explained(request: Request, fn, conn, key: str):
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
