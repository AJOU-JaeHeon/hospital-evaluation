-- 지역의 일반 병원급 기관에서 확인되는 뇌졸중 참고 자원과 공식 평가 행을 한 번에 읽는다.
WITH 지역병원 AS (
    SELECT h.병원키, h.병원명, j.종별명, e.결과구분, e.등급,
           COUNT(*) OVER () AS 전체시설수
    FROM 병원 h
    JOIN 종별 j ON j.종별코드 = h.종별코드
    LEFT JOIN 병원_평가 e ON e.병원키 = h.병원키 AND e.항목코드 = '01'
    WHERE h.시군구코드 = %(시군구코드)s AND h.종별코드 IN ('01', '11', '21')
    ORDER BY h.병원명, h.병원키
    LIMIT 20
), 확인 AS (
    SELECT h.병원키, '전문의' AS 종류, c.과목명 AS 이름, r.근거, d.전문의수 AS 수
    FROM 지역병원 h
    CROSS JOIN 평가항목_필요과목 r
    JOIN 진료과목 c ON c.과목코드 = r.과목코드
    LEFT JOIN 병원_진료과목 d ON d.병원키 = h.병원키 AND d.과목코드 = r.과목코드
    WHERE r.항목코드 = '01'
    UNION ALL
    SELECT h.병원키, '장비', c.장비명, r.근거, d.대수
    FROM 지역병원 h
    CROSS JOIN 평가항목_필요장비 r
    JOIN 장비 c ON c.장비코드 = r.장비코드
    LEFT JOIN 병원_장비 d ON d.병원키 = h.병원키 AND d.장비코드 = r.장비코드
    WHERE r.항목코드 = '01'
)
SELECT h.*, r.종류, r.이름, r.수, r.근거
FROM 지역병원 h
LEFT JOIN 확인 r ON r.병원키 = h.병원키
ORDER BY h.병원명, h.병원키, r.종류, r.이름
