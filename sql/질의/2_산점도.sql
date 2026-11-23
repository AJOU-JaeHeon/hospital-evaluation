-- 쓰임: P05 거리–품질 점수 그림
-- 명세서 문장 27: 병원마다 점 하나(가로 직선거리, 세로 축소점수). 품질 점수가 있는 병원만 점이 된다.
-- 대표 위치에서 max_km 이내만 낸다. 경계선은 파이썬 pareto_front가 계산한다.
SELECT h.병원키, h.병원명,
       ST_Distance_Sphere(h.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 AS 거리_km,
       q.축소점수
FROM 시군구 g
JOIN 병원품질점수 q ON q.모델버전 = %(모델버전)s
JOIN 병원 h ON h.병원키 = q.병원키
WHERE g.시군구코드 = %(시군구코드)s
  AND ST_Distance_Sphere(h.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 <= %(max_km)s
ORDER BY 거리_km, h.병원키
