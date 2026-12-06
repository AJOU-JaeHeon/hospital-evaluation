-- 시도·평가항목의 공식 상위 평가 병원을 센다. 기존 모델 후보와 이름순 대안을 함께 조회한다.
WITH 공식상위 AS (
    SELECT h.병원키, h.병원명, s.시도명, g.시군구명, j.종별명,
           e.결과구분, e.등급, q.축소점수, q.규모예측점수, q.잔차, q.평가항목수,
           (COALESCE(q.숨은우수여부, FALSE) AND q.규모예측점수 IS NOT NULL AND q.잔차 IS NOT NULL) AS 숨은우수여부
    FROM 병원_평가 e
    JOIN 병원 h ON h.병원키 = e.병원키
    JOIN 종별 j ON j.종별코드 = h.종별코드
    LEFT JOIN 시군구 g ON g.시군구코드 = h.시군구코드
    LEFT JOIN 시도 s ON s.시도코드 = g.시도코드
    LEFT JOIN 병원품질점수 q ON q.병원키 = h.병원키 AND q.모델버전 = %(모델버전)s
    WHERE e.항목코드 = %(항목코드)s
      AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
      AND (%(시도코드)s IS NULL OR s.시도코드 = %(시도코드)s)
), 집계 AS (
    SELECT 공식상위.*,
           COUNT(*) OVER () AS 공식상위수,
           SUM(규모예측점수 IS NOT NULL AND 잔차 IS NOT NULL) OVER () AS 규모예측수,
           ROW_NUMBER() OVER (
               PARTITION BY 숨은우수여부
               ORDER BY CASE WHEN 숨은우수여부 THEN 잔차 END DESC, 병원명, 병원키
           ) AS 목록순서
    FROM 공식상위
)
SELECT * FROM 집계
WHERE 숨은우수여부 OR 목록순서 <= 8
ORDER BY 숨은우수여부 DESC, 목록순서
