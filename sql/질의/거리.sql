-- 쓰임: P03 질환별 1등급 병원 찾기 (두 지점의 직선거리 계산, 화면 1·2·4 공통)
-- 점은 SRID 4326이고 좌표 순서는 (위도, 경도)다. ST_Distance_Sphere는 m를 돌려주므로 1000으로 나눠 km로 쓴다.
SELECT ST_Distance_Sphere(ST_GeomFromText(CONCAT('POINT(', %(lat1)s, ' ', %(lon1)s, ')'), 4326),
                          ST_GeomFromText(CONCAT('POINT(', %(lat2)s, ' ', %(lon2)s, ')'), 4326)) / 1000 AS 거리_km
