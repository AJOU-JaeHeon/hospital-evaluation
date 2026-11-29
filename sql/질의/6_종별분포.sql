-- 쓰임: P27 대시보드 조회
-- 명세서 문장 41: 종별 병원 수. 병원이 한 곳도 없는 종별은 내지 않는다.
SELECT j.종별코드, j.종별명, COUNT(*) AS 병원수
FROM 종별 j
JOIN 병원 h ON h.종별코드 = j.종별코드
GROUP BY j.종별코드, j.종별명
ORDER BY 병원수 DESC, j.종별코드
