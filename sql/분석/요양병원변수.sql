-- 쓰임: P26 요양병원 등급 분석(음성 결과)
-- 요양병원변수.sql: 요양병원(종별 28)의 항목 10 등급(결과구분 '등급', 1~5)과 설명 변수를 병원 한 행씩 꺼낸다.
-- 간호등급은 유형 6개를 열로 펼친다(값은 '1'~'6', 'A', 'S' 문자 그대로. 숫자화는 파이썬에서 한다).
-- 장비 총대수는 상관 부질의로 센다. 병원_간호등급 join이 행을 곱하지 않도록 병원 단위로 묶는다.
SELECT h.병원키, e.등급 AS 등급, h.개설일, h.총의사수, h.의과전문의수, h.총병상수,
       (SELECT COALESCE(SUM(q.대수), 0) FROM 병원_장비 q WHERE q.병원키 = h.병원키) AS 장비총대수,
       MAX(CASE WHEN g.유형코드 = '01' THEN g.등급 END) AS 간호_01,
       MAX(CASE WHEN g.유형코드 = '02' THEN g.등급 END) AS 간호_02,
       MAX(CASE WHEN g.유형코드 = '03' THEN g.등급 END) AS 간호_03,
       MAX(CASE WHEN g.유형코드 = '04' THEN g.등급 END) AS 간호_04,
       MAX(CASE WHEN g.유형코드 = '05' THEN g.등급 END) AS 간호_05,
       MAX(CASE WHEN g.유형코드 = '06' THEN g.등급 END) AS 간호_06
FROM 병원 h
JOIN 병원_평가 e ON e.병원키 = h.병원키 AND e.항목코드 = '10' AND e.결과구분 = '등급'
LEFT JOIN 병원_간호등급 g ON g.병원키 = h.병원키
WHERE h.종별코드 = '28'
GROUP BY h.병원키, e.등급, h.개설일, h.총의사수, h.의과전문의수, h.총병상수;
