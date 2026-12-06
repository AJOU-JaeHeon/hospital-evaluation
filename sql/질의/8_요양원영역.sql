-- 두 기관의 최신 시설 정기평가와 같은 연도·급여종류의 공개 영역 점수를 연결한다.
SELECT c.기관코드, c.평가연도, c.급여종류, c.총점, a.영역명, a.점수
FROM v_요양원_현재등급 c
LEFT JOIN 요양평가_영역점수 a
  ON a.기관코드 = c.기관코드 AND a.평가구분 = '정기'
  AND a.평가연도 = c.평가연도 AND a.급여종류 = c.급여종류
WHERE c.기관코드 IN (%(first)s, %(second)s)
ORDER BY c.기관코드, a.영역명
