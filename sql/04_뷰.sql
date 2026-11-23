-- 쓰임: P21 뷰 생성
-- 04_뷰.sql: 뷰 3개. CREATE OR REPLACE라 다시 실행해도 된다. 문장 끝 ;는 줄 끝에만 둔다(db.run_sql_file 분리 규칙).
--
-- 1등급의 정의는 설계/01_용어정의.md의 1등급과 같다.
--   (결과구분 = '등급' AND 등급 = 1) OR (항목코드 = '16' AND 결과구분 = '양호')
--   천식(항목 16)은 1등급 값이 없어서 양호를 1등급으로 본다. 앱 find_top(Task 14)도 같은 뜻으로 쓴다.
--
-- v_시도별_1등급_인구대비 (P09)
--   시도 x 평가항목에서 시작하고 1등급 병원 수를 LEFT JOIN으로 센다. 1등급 병원이 없는 시도도 0으로 나온다.
--   총인구수 = 인구 테이블의 가장 최근 통계연월을 시군구별로 더해 시도별로 합친다.
--   인구가 없거나 0이면 총인구수 또는 인구10만명당이 NULL이다(0으로 나누지 않고 값을 지어내지 않는다).
CREATE OR REPLACE VIEW v_시도별_1등급_인구대비 AS
SELECT s.시도코드, s.시도명, a.항목코드, a.항목명,
       COALESCE(c.병원수, 0) AS 일등급병원수,
       p.총인구수,
       CASE WHEN p.총인구수 IS NULL OR p.총인구수 = 0 THEN NULL
            ELSE ROUND(COALESCE(c.병원수, 0) * 100000.0 / p.총인구수, 2) END AS 인구10만명당
FROM 시도 s
CROSS JOIN 평가항목 a
LEFT JOIN (
    SELECT g.시도코드, e.항목코드, COUNT(*) AS 병원수
    FROM 병원_평가 e
    JOIN 병원 h ON h.병원키 = e.병원키
    JOIN 시군구 g ON g.시군구코드 = h.시군구코드
    WHERE (e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호')
    GROUP BY g.시도코드, e.항목코드
) c ON c.시도코드 = s.시도코드 AND c.항목코드 = a.항목코드
LEFT JOIN (
    SELECT g.시도코드, SUM(i.총인구수) AS 총인구수
    FROM 인구 i
    JOIN 시군구 g ON g.시군구코드 = i.시군구코드
    WHERE i.통계연월 = (SELECT MAX(통계연월) FROM 인구)
    GROUP BY g.시도코드
) p ON p.시도코드 = s.시도코드;
--
-- v_질환별_서울진료비율 (P08)
--   서울 시도코드는 110000이다. 100 x 서울 환자수 / 전국 환자수, 소수 첫째 자리. 전국이 0이면 NULL이다.
CREATE OR REPLACE VIEW v_질환별_서울진료비율 AS
SELECT d.상병코드, b.상병명, d.연도,
       d.환자수 AS 서울환자수,
       n.환자수 AS 전국환자수,
       CASE WHEN n.환자수 = 0 THEN NULL ELSE ROUND(100.0 * d.환자수 / n.환자수, 1) END AS 서울비율
FROM 질병통계 d
JOIN 상병 b ON b.상병코드 = d.상병코드
JOIN 질병통계_전국 n ON n.상병코드 = d.상병코드 AND n.연도 = d.연도
WHERE d.시도코드 = '110000';
--
-- v_빅5급병원 (P04, P10)
--   같은 모델버전에서 비교기준병원 빅5의 최저 축소점수 이상인 병원이다.
--   빅5 점수가 하나도 없는 모델버전은 기준이 없어 행이 나오지 않는다.
CREATE OR REPLACE VIEW v_빅5급병원 AS
SELECT h.병원키, h.병원명, h.시군구코드, q.축소점수, q.모델버전
FROM 병원품질점수 q
JOIN 병원 h ON h.병원키 = q.병원키
JOIN (
    SELECT q2.모델버전, MIN(q2.축소점수) AS 최저축소점수
    FROM 병원품질점수 q2
    JOIN 비교기준병원 b ON b.병원키 = q2.병원키 AND b.그룹명 = '빅5'
    GROUP BY q2.모델버전
) m ON m.모델버전 = q.모델버전
WHERE q.축소점수 >= m.최저축소점수;
