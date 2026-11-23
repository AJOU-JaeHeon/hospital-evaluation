-- 쓰임: P06 병원 상세 조회
-- 명세서 문장 28: 장비와 대수.
SELECT q.장비코드, q.장비명, d.대수
FROM 병원_장비 d
JOIN 장비 q ON q.장비코드 = d.장비코드
WHERE d.병원키 = %(병원키)s
ORDER BY q.장비코드
