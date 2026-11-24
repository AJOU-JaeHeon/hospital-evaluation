-- 쓰임: P04 빅5급 가까운 병원 찾기
-- 명세서 문장 27: 빅5급 병원(v_빅5급병원)을 시군구 대표 위치에서 가까운 순으로 낸다.
-- 빅5까지_km = 대표 위치에서 가장 가까운 비교기준병원(그룹명 빅5)까지의 직선거리.
-- 절약 거리(max(0, 빅5까지 - 거리))는 저장하지 않고 파이썬에서 계산한다.
SELECT h.병원키, h.병원명, v.축소점수,
       ST_Distance_Sphere(h.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 AS 거리_km,
       (SELECT MIN(ST_Distance_Sphere(hb.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326))) / 1000
          FROM 비교기준병원 c
          JOIN 병원 hb ON hb.병원키 = c.병원키
         WHERE c.그룹명 = '빅5') AS 빅5까지_km
FROM 시군구 g
JOIN v_빅5급병원 v ON v.모델버전 = %(모델버전)s
JOIN 병원 h ON h.병원키 = v.병원키
WHERE g.시군구코드 = %(시군구코드)s
ORDER BY 거리_km, h.병원키
LIMIT %(limit)s
