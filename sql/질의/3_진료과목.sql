-- 쓰임: P06 병원 상세 조회
-- 명세서 문장 28: 진료과목별 전문의수.
SELECT c.과목코드, c.과목명, d.전문의수
FROM 병원_진료과목 d
JOIN 진료과목 c ON c.과목코드 = d.과목코드
WHERE d.병원키 = %(병원키)s
ORDER BY d.전문의수 DESC, c.과목코드
