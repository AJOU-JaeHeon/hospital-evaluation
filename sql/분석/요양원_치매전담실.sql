-- 쓰임: P30 요양원 인력 등급 분석의 한계 수치(Task 29 보강)
-- 요양원_치매전담실.sql: 치매전담실 정원(유형코드 G·M로 시작, 정원 합 > 0)이 있는 기관마다
--   치매전담실 정원 합, 입소 정원 합(입소여부 1 유형, 없으면 0), 과소 = 입소 정원 < 치매전담실 정원 을 낸다.
--   H·I(주야간보호 내 치매전담) 유형은 센 값에 넣지 않는다(조정자 정의: 189곳 중 33곳).
SELECT d.기관코드, d.치매전담실정원, COALESCE(i.입소정원, 0) AS 입소정원,
       (COALESCE(i.입소정원, 0) < d.치매전담실정원) AS 과소
FROM (SELECT 기관코드, SUM(정원) AS 치매전담실정원 FROM 요양기관_정원
      WHERE 유형코드 REGEXP '^[GM]' GROUP BY 기관코드 HAVING SUM(정원) > 0) d
LEFT JOIN (SELECT p.기관코드, SUM(p.정원) AS 입소정원 FROM 요양기관_정원 p
           JOIN 요양기관유형 t ON t.유형코드 = p.유형코드 AND t.입소여부 = 1 GROUP BY p.기관코드) i
       ON i.기관코드 = d.기관코드
ORDER BY d.기관코드;
