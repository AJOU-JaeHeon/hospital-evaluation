"""읽기 전용 API. 응답은 앱/질의.py가 돌려주는 값을 JSON으로 바꾼 것이고 키 이름은 바꾸지 않는다.
경로 변수 이름은 Starlette가 영문자만 받아서 영문으로 쓴다.
/api/sggu/{시군구코드}/hospitals의 목록은 시군구 대표 위치에서 가까운 순이다. 다른 시군구의 병원이 섞일 수 있고,
없는 시군구 코드도 404가 아니라 200과 목록을 돌려준다. 행마다 거리_km와 주소가 있어 화면이 그 사실을 알릴 수 있다.
PyMySQL은 블로킹이라 경로 함수는 일반 def로 둔다(FastAPI가 스레드 풀에서 돌린다)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder

from 앱 import 질의
from 앱.문구 import NO_LTC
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
