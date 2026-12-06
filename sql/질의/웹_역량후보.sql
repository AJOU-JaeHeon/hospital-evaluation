-- 쓰임: 다차원 역량·빅5 Hospital Twin·파레토·TOPSIS 의사결정 후보 조회
-- 기준점(시군구 대표 지점 또는 사용자 좌표)에서 선택 평가항목의 공개 평가 보유 병원과 직선거리를 조회한다.
-- 빅5 비교기준병원은 반경·개수 제한 없이 기준점으로 함께 읽는다.
WITH 기준점 AS (
    SELECT ST_SRID(POINT(%(lon)s, %(lat)s), 4326) AS 위치
    WHERE %(lat)s IS NOT NULL
    UNION ALL
    SELECT ST_SRID(POINT(대표경도, 대표위도), 4326)
    FROM 시군구 WHERE 시군구코드 = %(시군구코드)s
), 후보 AS (
    SELECT h.병원키, h.병원명, j.종별명, s.시도명, g.시군구명, h.주소, h.전화번호,
           h.위도, h.경도, h.총의사수, h.의과전문의수, h.총병상수,
           e.결과구분, e.등급,
           ST_Distance_Sphere(h.위치, 기준점.위치) / 1000 AS 거리_km,
           (b.병원키 IS NOT NULL) AS 빅5여부,
           q.축소점수, q.규모예측점수, q.잔차, q.숨은우수여부, q.평가항목수
    FROM 병원_평가 e
    JOIN 병원 h ON h.병원키 = e.병원키
    JOIN 종별 j ON j.종별코드 = h.종별코드
    JOIN 시군구 g ON g.시군구코드 = h.시군구코드
    JOIN 시도 s ON s.시도코드 = g.시도코드
    CROSS JOIN 기준점
    LEFT JOIN 비교기준병원 b ON b.병원키 = h.병원키 AND b.그룹명 = '빅5'
    LEFT JOIN 병원품질점수 q ON q.병원키 = h.병원키 AND q.모델버전 = %(모델버전)s
    WHERE e.항목코드 = %(항목코드)s AND 기준점.위치 IS NOT NULL
      AND (%(등급범위)s = 'all'
           OR (e.결과구분 = '등급' AND e.등급 = 1)
           OR (e.항목코드 = '16' AND e.결과구분 = '양호')
           OR b.병원키 IS NOT NULL)
      AND (e.결과구분 = '등급' OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
    HAVING 거리_km IS NOT NULL
)
SELECT *
FROM 후보
ORDER BY 빅5여부 DESC, 거리_km, 병원키
LIMIT %(후보한도)s;
