-- 쓰임: P27 대시보드 조회
-- 홈의 "원본에 없는 정보" 흐름 숫자. 한 행을 낸다. 종합병원급 = 종별코드 01·11.
-- 등급병원수: 종합병원급 중 등급 행이 있는 병원 수. 등급칸수: 그 병원 x 모델 항목 중 등급 행 수.
SELECT (SELECT COUNT(DISTINCT e.병원키)
          FROM 병원_평가 e JOIN 병원 h ON h.병원키 = e.병원키
         WHERE h.종별코드 IN ('01', '11') AND e.결과구분 = '등급') AS 등급병원수,
       (SELECT COUNT(*) FROM 품질모델_항목 WHERE 모델버전 = %(모델버전)s) AS 모델항목수,
       (SELECT COUNT(*)
          FROM 병원_평가 e
          JOIN 병원 h ON h.병원키 = e.병원키
          JOIN 품질모델_항목 m ON m.항목코드 = e.항목코드 AND m.모델버전 = %(모델버전)s
         WHERE h.종별코드 IN ('01', '11') AND e.결과구분 = '등급') AS 등급칸수,
       (SELECT COUNT(*) FROM 병원품질점수 WHERE 모델버전 = %(모델버전)s) AS 품질점수_병원수,
       (SELECT COUNT(*) FROM 병원품질점수 WHERE 모델버전 = %(모델버전)s AND 숨은우수여부) AS 숨은우수_병원수
