-- 현재 시설 유형(동시에 제공하는 시설급여 유형의 조합)과 등록 정원으로 인력 비교군을 만든다.
WITH 시설유형 AS (
    SELECT p.기관코드, GROUP_CONCAT(p.유형코드 ORDER BY p.유형코드) AS 유형
    FROM 요양기관_정원 p
    JOIN 요양기관유형 t ON t.유형코드 = p.유형코드 AND t.입소여부 = 1
    GROUP BY p.기관코드
), 전체 AS (
    SELECT r.기관코드, r.입소정원, r.요양보호사당정원, r.간호인력당정원, t.유형,
           CASE WHEN r.입소정원 <= 0 OR r.입소정원 IS NULL THEN NULL
                WHEN r.입소정원 < 10 THEN '10명 미만'
                WHEN r.입소정원 < 30 THEN '10~29명'
                WHEN r.입소정원 < 100 THEN '30~99명'
                ELSE '100명 이상' END AS 정원구간
    FROM v_요양원_인력비율 r
    JOIN 시설유형 t ON t.기관코드 = r.기관코드
), 선택군 AS (
    SELECT DISTINCT 유형, 정원구간 FROM 전체 WHERE 기관코드 IN (%(first)s, %(second)s)
)
SELECT r.기관코드, r.유형, r.정원구간, r.요양보호사당정원, r.간호인력당정원
FROM 전체 r
JOIN 선택군 c ON c.유형 = r.유형 AND c.정원구간 = r.정원구간
