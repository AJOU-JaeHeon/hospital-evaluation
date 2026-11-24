-- 쓰임: P10 시군구별 사각지대 거리 조회
-- 명세서 문장 31: 시군구마다 대표 위치에서 가장 가까운 1등급 병원, 가장 가까운 빅5급 병원까지의 직선거리(km).
-- 사각지대 기준값은 두지 않는다. 해당 병원이 하나도 없으면 NULL이다. 1등급 = 등급 1, 또는 항목 16의 양호.
SELECT g.시군구코드, s.시도명, g.시군구명, g.대표위도, g.대표경도,
       (SELECT MIN(ST_Distance_Sphere(hb.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326))) / 1000
          FROM v_빅5급병원 v
          JOIN 병원 hb ON hb.병원키 = v.병원키
         WHERE v.모델버전 = %(모델버전)s) AS 빅5급까지_km,
       (SELECT MIN(ST_Distance_Sphere(h1.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326))) / 1000
          FROM 병원_평가 e
          JOIN 병원 h1 ON h1.병원키 = e.병원키
         WHERE e.항목코드 = %(항목코드)s
           AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))) AS 일등급까지_km
FROM 시군구 g
JOIN 시도 s ON s.시도코드 = g.시도코드
WHERE g.대표위도 IS NOT NULL AND g.대표경도 IS NOT NULL
ORDER BY g.시군구코드
