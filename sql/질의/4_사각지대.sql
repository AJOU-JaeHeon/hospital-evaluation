-- 쓰임: P10 시군구별 사각지대 거리 조회
-- 명세서 문장 31: 시군구마다 대표 위치에서 가장 가까운 1등급 병원, 가장 가까운 빅5급 병원까지의 직선거리(km).
-- 사각지대 기준값은 두지 않는다. 해당 병원이 하나도 없으면 NULL이다. 1등급 = 등급 1, 또는 항목 16의 양호.
-- 먼저 대상 목록을 한 번 만든다. DISTINCT가 MySQL의 CTE 병합을 막아 지역마다 병원과 등급을 다시 조인하지 않는다.
WITH 지역 AS (
    SELECT DISTINCT g.시군구코드, s.시도명, g.시군구명, g.대표위도, g.대표경도,
           ST_SRID(POINT(g.대표경도, g.대표위도), 4326) AS 기준점
    FROM 시군구 g JOIN 시도 s ON s.시도코드 = g.시도코드
    WHERE g.대표위도 IS NOT NULL AND g.대표경도 IS NOT NULL
), 빅5후보 AS (
    SELECT DISTINCT h.병원키, h.위치
    FROM v_빅5급병원 v JOIN 병원 h ON h.병원키 = v.병원키
    WHERE v.모델버전 = %(모델버전)s
), 일등급후보 AS (
    SELECT DISTINCT h.병원키, h.위치, ST_Latitude(h.위치) AS 위도
    FROM 병원_평가 e JOIN 병원 h ON h.병원키 = e.병원키
    WHERE e.항목코드 = %(항목코드)s
      AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
)
SELECT g.시군구코드, g.시도명, g.시군구명, g.대표위도, g.대표경도,
       (SELECT MIN(ST_Distance_Sphere(h.위치, g.기준점)) / 1000 FROM 빅5후보 h) AS 빅5급까지_km,
       CASE WHEN 주변.최소_km < 50 THEN 주변.최소_km
            ELSE (SELECT MIN(ST_Distance_Sphere(h.위치, g.기준점)) / 1000 FROM 일등급후보 h)
       END AS 일등급까지_km
FROM 지역 g
-- 위도 차이가 0.5도를 넘으면 구면 최단거리는 55km를 넘는다. 50km 이내 후보가 없을 때만 전국을 다시 본다.
LEFT JOIN LATERAL (
    SELECT MIN(ST_Distance_Sphere(h.위치, g.기준점)) / 1000 AS 최소_km
    FROM 일등급후보 h
    WHERE h.위도 BETWEEN g.대표위도 - 0.5 AND g.대표위도 + 0.5
) 주변 ON TRUE
ORDER BY g.시군구코드
