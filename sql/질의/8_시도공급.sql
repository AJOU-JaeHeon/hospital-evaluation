-- 쓰임: P31 지역 요양 공급 조회
-- 명세서 문장 55, 56, 60: 시도별 고령 인구 1천 명당 입소 정원(막대 그림). 시도의 입소 정원 합 / 시도의 고령 인구 합 x 1000.
-- 시군구 확인 누락이 있는 시도와 고령 인구가 비어 있는 시군구가 하나라도 있는 시도는 합이 모자라므로 뺀다.
SELECT d.시도코드, d.시도명,
       SUM(s.입소시설수) AS 입소시설수, SUM(s.입소정원) AS 입소정원, SUM(p.고령인구수) AS 고령인구수,
       1000.0e0 * SUM(s.입소정원) / SUM(p.고령인구수) AS 고령천명당정원
FROM v_시군구_요양공급 s
JOIN 시군구 g ON g.시군구코드 = s.시군구코드
JOIN 시도 d ON d.시도코드 = g.시도코드
LEFT JOIN 인구 p ON p.시군구코드 = s.시군구코드 AND p.통계연월 = (SELECT MAX(통계연월) FROM 인구)
GROUP BY d.시도코드, d.시도명
HAVING SUM(s.대응누락) = 0 AND SUM(p.고령인구수 IS NULL) = 0 AND SUM(p.고령인구수) > 0
ORDER BY 고령천명당정원, d.시도코드
