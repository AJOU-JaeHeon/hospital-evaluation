-- 프로젝트에 등록된 항목별 구조 참고 자료. 원본 행이 없는 항목의 값은 NULL이다.
SELECT r.항목코드, a.항목명, '전문의' AS 종류, c.과목명 AS 이름, r.근거, d.전문의수 AS 수
FROM 평가항목_필요과목 r
JOIN 평가항목 a ON a.항목코드 = r.항목코드
JOIN 진료과목 c ON c.과목코드 = r.과목코드
LEFT JOIN 병원_진료과목 d ON d.병원키 = %(병원키)s AND d.과목코드 = r.과목코드
UNION ALL
SELECT r.항목코드, a.항목명, '장비' AS 종류, e.장비명 AS 이름, r.근거, d.대수 AS 수
FROM 평가항목_필요장비 r
JOIN 평가항목 a ON a.항목코드 = r.항목코드
JOIN 장비 e ON e.장비코드 = r.장비코드
LEFT JOIN 병원_장비 d ON d.병원키 = %(병원키)s AND d.장비코드 = r.장비코드
ORDER BY 항목코드, 종류, 이름
