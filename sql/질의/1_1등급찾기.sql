-- 쓰임: P03 질환별 1등급 병원 찾기
-- 명세서 문장 25, 26, 29. 고른 시군구의 대표 위치에서 그 항목 1등급 병원까지 직선거리(km)를 구해 가까운 순으로 낸다.
-- 1등급 = 등급 1, 또는 항목 16(천식)의 양호. 필요과목 충족 = 전문의수 1 이상, 필요장비 충족 = 대수 1 이상.
-- 품질 점수는 LEFT JOIN이라 없는 병원은 NULL이다(종합병원급만 있다).
SELECT h.병원키, h.병원명, j.종별명, h.주소,
       ST_Distance_Sphere(h.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 AS 거리_km,
       q.축소점수,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r
          JOIN 병원_진료과목 d ON d.과목코드 = r.과목코드 AND d.병원키 = h.병원키
         WHERE r.항목코드 = e.항목코드 AND d.전문의수 >= 1) AS 필요과목_충족,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r WHERE r.항목코드 = e.항목코드) AS 필요과목_전체,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r
          JOIN 병원_장비 d ON d.장비코드 = r.장비코드 AND d.병원키 = h.병원키
         WHERE r.항목코드 = e.항목코드 AND d.대수 >= 1) AS 필요장비_충족,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r WHERE r.항목코드 = e.항목코드) AS 필요장비_전체
FROM 시군구 g
JOIN 병원_평가 e ON e.항목코드 = %(항목코드)s
JOIN 병원 h ON h.병원키 = e.병원키
JOIN 종별 j ON j.종별코드 = h.종별코드
LEFT JOIN 병원품질점수 q ON q.병원키 = h.병원키 AND q.모델버전 = %(모델버전)s
WHERE g.시군구코드 = %(시군구코드)s
  AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
ORDER BY 거리_km, h.병원키
LIMIT %(limit)s
