-- 쓰임: P27 대시보드 조회
-- 명세서 문장 41: 요약 카드와 데이터 현황의 숫자를 모두 DB에서 센다. 한 행을 낸다.
-- 요양원수 = 입소 유형 정원이 있는 장기요양기관 수(v_요양원_인력비율의 행 수). 요양평가_최신판은 평가 원본판 날짜(없으면 NULL).
-- 종합병원급 = 종별코드 01(상급종합), 11(종합병원). 인구가 없으면 인구_적재월은 NULL이다.
SELECT (SELECT COUNT(*) FROM 병원) AS 병원수,
       (SELECT COUNT(*) FROM 병원 WHERE 종별코드 IN ('01', '11')) AS 종합병원급_병원수,
       (SELECT COUNT(*) FROM 병원품질점수 WHERE 모델버전 = %(모델버전)s) AS 품질점수_병원수,
       (SELECT COUNT(*) FROM 병원품질점수 WHERE 모델버전 = %(모델버전)s AND 숨은우수여부) AS 숨은우수_병원수,
       (SELECT COUNT(*) FROM 평가항목) AS 평가항목수,
       (SELECT MIN(연도) FROM 질병통계) AS 질병통계_최소연도,
       (SELECT MAX(연도) FROM 질병통계) AS 질병통계_최대연도,
       (SELECT MAX(통계연월) FROM 인구) AS 인구_적재월,
       (SELECT COUNT(*) FROM v_요양원_인력비율) AS 요양원수,
       (SELECT MAX(원본판) FROM 요양기관_평가) AS 요양평가_최신판
