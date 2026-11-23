-- 쓰임: P11 관심 병원 목록 조회
-- 명세서 문장 32: 관심병원 목록(병원명, 등록일, 메모).
SELECT f.병원키, h.병원명, f.등록일, f.메모
FROM 관심병원 f
JOIN 병원 h ON h.병원키 = f.병원키
WHERE f.사용자번호 = %(사용자번호)s
ORDER BY f.등록일 DESC, h.병원명
