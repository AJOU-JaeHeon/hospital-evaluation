-- 쓰임: 웹 지역 의료·돌봄 비교. 시군구 대표 지점의 병원 접근성과 요양원 입소 정원.
-- 가장 가까운 병원은 심평원 수집판의 선택 항목 1등급 중 전국에서 찾는다.
-- 요양 정원과 고령 인구는 기존 v_시군구_요양공급과 같은 자료를 쓴다.
SELECT g.시군구코드, g.시군구명, s.시도코드, s.시도명,
       n.병원키 AS 가까운병원키, n.병원명 AS 가까운병원명, n.거리_km,
       hg.시군구명 AS 병원시군구명, hs.시도명 AS 병원시도명,
       (g.대표위도 IS NULL OR g.대표경도 IS NULL) AS 대표지점없음,
       (g.행정기관코드 IS NULL) AS 행정코드없음,
       c.대응누락, c.입소정원, c.고령천명당정원, p.고령인구수
FROM 시군구 g
JOIN 시도 s ON s.시도코드 = g.시도코드
LEFT JOIN LATERAL (
    SELECT b.병원키, b.병원명, b.시군구코드,
           ST_Distance_Sphere(b.위치,
               ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 AS 거리_km
    FROM 병원_평가 e
    JOIN 병원 b ON b.병원키 = e.병원키
    WHERE e.항목코드 = %(항목코드)s AND e.결과구분 = '등급' AND e.등급 = 1
      AND b.위치 IS NOT NULL AND g.대표위도 IS NOT NULL AND g.대표경도 IS NOT NULL
    ORDER BY 거리_km, b.병원키
    LIMIT 1
) n ON TRUE
LEFT JOIN 시군구 hg ON hg.시군구코드 = n.시군구코드
LEFT JOIN 시도 hs ON hs.시도코드 = hg.시도코드
LEFT JOIN v_시군구_요양공급 c ON c.시군구코드 = g.시군구코드
LEFT JOIN 인구 p ON p.시군구코드 = g.시군구코드 AND p.통계연월 = (SELECT MAX(통계연월) FROM 인구)
ORDER BY g.시군구코드
