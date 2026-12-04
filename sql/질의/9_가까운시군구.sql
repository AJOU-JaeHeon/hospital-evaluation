-- 쓰임: P38 내 위치로 가까운 시군구 찾기(웹앱 부모님 화면)
-- 설계/2026-12-02-웹앱-운영-설계.md 6절. 위치가 NOT NULL인 병원 중 (위도, 경도)에서 가장 가까운 병원이 속한 시군구를 낸다.
-- 점은 ST_SRID(POINT(경도, 위도), 4326)로 만든다. 좌표는 바인딩 값이고 문자열로 이어 붙이지 않는다. POINT 함수는 (x=경도, y=위도) 순서로 받는다. 이는 WKT POINT(위도 경도)와 SRID 4326 축 순서에서 같은 점이다.
SELECT g.시군구코드, g.시도코드, s.시도명, g.시군구명,
       ST_Distance_Sphere(h.위치, ST_SRID(POINT(%(lon)s, %(lat)s), 4326)) / 1000 AS 거리_km
FROM 병원 h
JOIN 시군구 g ON g.시군구코드 = h.시군구코드
JOIN 시도 s ON s.시도코드 = g.시도코드
WHERE h.위치 IS NOT NULL
ORDER BY 거리_km, h.병원키
LIMIT 1
