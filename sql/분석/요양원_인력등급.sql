-- 쓰임: P30 요양원 인력 비율과 평가 등급 분석(Task 29)
-- 요양원_인력등급.sql: 입소시설 정기평가가 매개변수 평가연도인 기관을 한 행씩 꺼낸다.
--   등급: 그 해 입소시설 정기평가(급여종류 01~03) 중 평가일자가 가장 늦은 한 건. 방문요양 등 재가 평가는 쓰지 않는다.
--   비율: v_요양원_인력비율 그대로(입소정원 0이거나 분모 0이면 NULL). 결측을 0으로 채우지 않는다.
--   사회복지사유무·의사유무: 입소 유형 인력 행의 합이 0보다 큰지(인력 행이 없으면 NULL). 의사 = 전임 + 촉탁.
--   유형: 입소 유형 중 정원이 가장 큰 유형코드(같으면 코드 순). 정원 행이 없으면 NULL.
WITH 평가 AS (
    SELECT 기관코드, 등급,
           ROW_NUMBER() OVER (PARTITION BY 기관코드 ORDER BY 평가일자 DESC, 급여종류) AS rn
    FROM 요양기관_평가
    WHERE 평가구분 = '정기' AND 평가연도 = %s AND LEFT(급여종류, 2) IN ('01', '02', '03')
), 주유형 AS (
    SELECT p.기관코드, p.유형코드,
           ROW_NUMBER() OVER (PARTITION BY p.기관코드 ORDER BY p.정원 DESC, p.유형코드) AS rn
    FROM 요양기관_정원 p
    JOIN 요양기관유형 t ON t.유형코드 = p.유형코드 AND t.입소여부 = 1
), 인력 AS (
    SELECT i.기관코드, SUM(i.사회복지사) AS 사회복지사, SUM(i.의사_전임 + i.의사_촉탁) AS 의사
    FROM 요양기관_인력 i
    JOIN 요양기관유형 t ON t.유형코드 = i.유형코드 AND t.입소여부 = 1
    GROUP BY i.기관코드
)
SELECT e.기관코드, e.등급,
       r.요양보호사당정원, r.간호인력당정원,
       CASE WHEN w.기관코드 IS NULL THEN NULL WHEN w.사회복지사 > 0 THEN 1 ELSE 0 END AS 사회복지사유무,
       CASE WHEN w.기관코드 IS NULL THEN NULL WHEN w.의사 > 0 THEN 1 ELSE 0 END AS 의사유무,
       r.입소정원, u.유형코드 AS 유형, o.설립주체, o.시도코드
FROM 평가 e
JOIN 요양기관 o ON o.기관코드 = e.기관코드
LEFT JOIN v_요양원_인력비율 r ON r.기관코드 = e.기관코드
LEFT JOIN 인력 w ON w.기관코드 = e.기관코드
LEFT JOIN 주유형 u ON u.기관코드 = e.기관코드 AND u.rn = 1
WHERE e.rn = 1
ORDER BY e.기관코드;
