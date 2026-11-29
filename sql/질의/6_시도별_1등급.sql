-- 쓰임: P27 대시보드 조회
-- 명세서 문장 41: 고른 평가항목의 시도별 1등급 병원 수. 시도 17개 전부(없으면 0).
-- 1등급 = 결과구분 등급 AND 등급 1, 또는 항목 16(천식)의 양호 (설계/01_용어정의.md)
SELECT s.시도코드, s.시도명, COALESCE(c.병원수, 0) AS 일등급병원수
FROM 시도 s
LEFT JOIN (
    SELECT g.시도코드, COUNT(*) AS 병원수
    FROM 병원_평가 e
    JOIN 병원 h ON h.병원키 = e.병원키
    JOIN 시군구 g ON g.시군구코드 = h.시군구코드
    WHERE e.항목코드 = %(항목코드)s
      AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
    GROUP BY g.시도코드
) c ON c.시도코드 = s.시도코드
ORDER BY s.시도코드
