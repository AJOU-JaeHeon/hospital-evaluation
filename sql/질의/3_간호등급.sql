-- 쓰임: P06 병원 상세 조회
-- 명세서 문장 28: 간호등급(유형별).
SELECT t.유형코드, t.유형명, n.등급
FROM 병원_간호등급 n
JOIN 간호등급유형 t ON t.유형코드 = n.유형코드
WHERE n.병원키 = %(병원키)s
ORDER BY t.유형코드
