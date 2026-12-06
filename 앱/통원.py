"""카카오맵에서 통원 비교에 쓸 공개 장소와 예상 시간·요금만 읽는다."""
import re

import requests


KAKAO_HOST = "https://dapi.kakao.com"
NO_ROUTE = {"STARTNODES_NULL", "ENDNODES_NULL", "EQUAL_POINTS", "NO_RESULTS"}
RAIL_NAME = re.compile(r"KTX|SRT|ITX|무궁화|새마을|누리로", re.IGNORECASE)
NOT_CONFIGURED = "카카오맵 자동 조회가 연결되지 않았어요. 비교표의 카카오맵 길찾기를 이용해 주세요."
TEMPORARY_ERROR = "카카오맵 응답을 받지 못했어요. 잠시 뒤 다시 조회해 주세요."


class TransitError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def coordinate(lat, lon):
    """외부 응답이나 기존 DB에서 가져온 좌표를 WGS84 범위 안의 두 실수로 바꾼다."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def leg(status, *, time=None, fare=None, transfers=None, rail=False):
    return {"상태": status, "시간_초": time, "요금_원": fare, "환승": transfers, "철도요금확인": rail}


def _unsigned(value):
    return value if type(value) is int and value >= 0 else None


def _has_intercity_rail(route):
    steps = route.get("steps")
    if not isinstance(steps, list):
        return False
    for step in steps:
        if not isinstance(step, dict):
            continue
        properties = step.get("properties")
        # 카카오맵 대중교통 REST 응답은 steps[].properties에 안내와 차량을 싣는다.
        details = properties if isinstance(properties, dict) else step
        if details.get("type") not in ("BUS", "WALKING") and RAIL_NAME.match(str(details.get("guidance", "")).lstrip()):
            return True
        vehicles = details.get("vehicles")
        if isinstance(vehicles, list) and any(
            RAIL_NAME.search(f"{vehicle.get('type', '')} {vehicle.get('name', '')}")
            for vehicle in vehicles if isinstance(vehicle, dict)
        ):
            return True
    return False


class KakaoTransit:
    def __init__(self, key, get=requests.get):
        self._key = key
        self._get = get

    @property
    def configured(self):
        return bool(self._key)

    def _read(self, path, params):
        if not self.configured:
            raise TransitError(NOT_CONFIGURED, 503)
        try:
            response = self._get(KAKAO_HOST + path, params=params, timeout=(2, 4), allow_redirects=False,
                                 headers={"Authorization": f"KakaoAK {self._key}"})
            if response.status_code == 429:
                raise TransitError("카카오맵 조회 한도에 도달했어요. 잠시 뒤 다시 시도해 주세요.", 429)
            if response.status_code in {401, 403}:
                raise TransitError("카카오맵 연결의 인증 또는 사용 권한을 확인해 주세요.", 503)
            if response.status_code != 200:
                raise TransitError(TEMPORARY_ERROR)
            payload = response.json()
        except (requests.RequestException, ValueError):
            raise TransitError(TEMPORARY_ERROR) from None
        if not isinstance(payload, dict):
            raise TransitError(TEMPORARY_ERROR)
        return payload

    def stations(self, name):
        payload = self._read("/v2/local/search/keyword.json", {"query": name, "size": 15})
        documents = payload.get("documents")
        if not isinstance(documents, list):
            raise TransitError(TEMPORARY_ERROR)
        found = []
        for item in documents:
            if not isinstance(item, dict):
                continue
            category = str(item.get("category_name", ""))
            if item.get("category_group_code") != "SW8" and not any(
                label in category for label in ("기차역", "정류장", "버스터미널", "버스 터미널")
            ):
                continue
            point = coordinate(item.get("y"), item.get("x"))
            if point is not None and item.get("place_name"):
                found.append({"이름": item["place_name"], "주소": item.get("road_address_name") or item.get("address_name"),
                              "lat": point[0], "lon": point[1]})
        return found

    def route(self, origin, destination):
        payload = self._read("/v2/routing/publictraffic", {
            "start_x": origin[1], "start_y": origin[0], "end_x": destination[1], "end_y": destination[0],
        })
        status = payload.get("status")
        if isinstance(status, str) and status in NO_ROUTE:
            return leg("경로 없음")
        if status != "OK" or not isinstance(payload.get("routes"), list):
            raise TransitError(TEMPORARY_ERROR)
        routes = []
        for route in payload["routes"]:
            if not isinstance(route, dict) or not isinstance(route.get("properties"), dict):
                continue
            props = route["properties"]
            duration = _unsigned(props.get("totalTime"))
            if duration is not None:
                routes.append((duration, route))
        if not routes:
            if payload["routes"]:
                raise TransitError(TEMPORARY_ERROR)
            return leg("경로 없음")
        duration, selected = min(routes, key=lambda row: row[0])
        props = selected["properties"]
        fare = props.get("fare")
        rail = _has_intercity_rail(selected)
        won = _unsigned(fare.get("value")) if isinstance(fare, dict) and not rail else None
        return leg("조회 완료", time=duration, fare=won, transfers=_unsigned(props.get("transfers")), rail=rail)


def round_trip(provider, origin, destination):
    if destination is None:
        return leg("목적지 위치 미확인"), leg("목적지 위치 미확인")
    results = []
    for start, end in ((origin, destination), (destination, origin)):
        try:
            results.append(provider.route(start, end))
        except TransitError as error:
            if error.status != 502:
                raise
            results.append(leg("조회 실패"))
    return tuple(results)
