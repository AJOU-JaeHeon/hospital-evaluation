-- 쓰임: P21 뷰 생성
-- 04_뷰.sql: 뷰 7개(병원 쪽 3개, 장기요양 쪽 4개). CREATE OR REPLACE라 다시 실행해도 된다. 문장 끝 ;는 줄 끝에만 둔다(db.run_sql_file 분리 규칙).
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
--
-- ===== 장기요양 뷰 4개 (req-v4 Task 27, 설계 5.2). 값은 저장하지 않고 조회할 때 계산한다. =====
-- 입소시설 급여종류는 평가 API의 급여종류 앞 두 글자 01(30인 이상), 02(10~30인), 03(10인 미만)이다. 04 방문요양 이하는 재가라서 요양원 등급에 쓰지 않는다.
-- 같은 해에 입소 급여종류 평가가 둘 이상이면 평가일자가 늦은 한 행을 쓴다(없어야 하지만 기본키가 급여종류까지라 막지 못한다).
--
-- v_요양원_현재등급 (P30)
--   기관마다 입소시설 정기평가 중 가장 최근 연도 한 행. 연도 상한은 두지 않는다.
--   이전주기 = 평가연도가 2025보다 오래됨(2025년 정기평가가 현재 주기다, 설계 5.1 ②). 수시연도·수시등급 = 그 정기평가보다 최근 연도의 입소시설 수시평가(없으면 NULL).
CREATE OR REPLACE VIEW v_요양원_현재등급 AS
WITH 정기 AS (
    SELECT 기관코드, 평가연도, 급여종류, 등급, 총점,
           ROW_NUMBER() OVER (PARTITION BY 기관코드 ORDER BY 평가연도 DESC, 평가일자 DESC, 급여종류) AS rn
    FROM 요양기관_평가
    WHERE 평가구분 = '정기' AND LEFT(급여종류, 2) IN ('01', '02', '03')
), 수시 AS (
    SELECT 기관코드, 평가연도, 등급,
           ROW_NUMBER() OVER (PARTITION BY 기관코드 ORDER BY 평가연도 DESC, 평가일자 DESC, 급여종류) AS rn
    FROM 요양기관_평가
    WHERE 평가구분 = '수시' AND LEFT(급여종류, 2) IN ('01', '02', '03')
)
SELECT a.기관코드, a.평가연도, a.급여종류, a.등급, a.총점,
       (a.평가연도 < 2025) AS 이전주기,
       s.평가연도 AS 수시연도, s.등급 AS 수시등급
FROM 정기 a
LEFT JOIN 수시 s ON s.기관코드 = a.기관코드 AND s.rn = 1 AND s.평가연도 > a.평가연도
WHERE a.rn = 1;
--
-- v_요양원_등급이력 (P30)
--   입소시설 정기평가를 연도순으로 이은 문자열(예 2021 A · 2025 A). 연속A = 가장 최근부터 끊기지 않은 A의 수.
--   변화 = 가장 최근 등급과 바로 앞 평가 등급의 비교(상승·같음·하락). 평가가 하나뿐이면 NULL. 총점은 주기 사이에서 비교하지 않는다.
CREATE OR REPLACE VIEW v_요양원_등급이력 AS
WITH 연도별 AS (
    SELECT 기관코드, 평가연도, 등급,
           ROW_NUMBER() OVER (PARTITION BY 기관코드, 평가연도 ORDER BY 평가일자 DESC, 급여종류) AS yr
    FROM 요양기관_평가
    WHERE 평가구분 = '정기' AND LEFT(급여종류, 2) IN ('01', '02', '03')
), 이력 AS (
    SELECT 기관코드, 평가연도, 등급,
           ROW_NUMBER() OVER (PARTITION BY 기관코드 ORDER BY 평가연도 DESC) AS rn,
           LEAD(등급) OVER (PARTITION BY 기관코드 ORDER BY 평가연도 DESC) AS 앞등급
    FROM 연도별
    WHERE yr = 1
)
SELECT 기관코드,
       GROUP_CONCAT(CONCAT(평가연도, ' ', 등급) ORDER BY 평가연도 SEPARATOR ' · ') AS 이력,
       CAST(COALESCE(MIN(CASE WHEN 등급 <> 'A' THEN rn END) - 1, COUNT(*)) AS SIGNED) AS 연속A,
       CASE WHEN COUNT(*) < 2 THEN NULL
            WHEN MAX(CASE WHEN rn = 1 THEN 등급 END) < MAX(CASE WHEN rn = 1 THEN 앞등급 END) THEN '상승'
            WHEN MAX(CASE WHEN rn = 1 THEN 등급 END) = MAX(CASE WHEN rn = 1 THEN 앞등급 END) THEN '같음'
            ELSE '하락' END AS 변화
FROM 이력
GROUP BY 기관코드;
--
-- v_요양원_인력비율 (P30)
--   입소여부 = 1인 유형(A01~A05, S41)의 정원과 인력만 더한다. 치매전담실(G·M·H·I) 유형은 입소여부 0이라 들어가지 않는다(설계 5.1 ①, 조정자 결정).
--   요양보호사당정원 = 입소정원 / 요양보호사 수, 간호인력당정원 = 입소정원 / (간호사 + 간호조무사). 분모가 0이거나 인력 행이 없으면 NULL.
--   입소정원이 0이면 두 비율 모두 NULL이다(정원 0인 10곳은 치매전담실 정원만 있어, 0.0으로 보이면 인력이 없는 것처럼 오해한다. Task 28 조정자 결정).
--   1.0e0을 곱해 실수로 나눈다(DECIMAL 나눗셈이 소수 넷째 자리에서 자르는 것을 피한다).
CREATE OR REPLACE VIEW v_요양원_인력비율 AS
SELECT c.기관코드, c.입소정원,
       CASE WHEN c.입소정원 = 0 OR w.요양보호사 IS NULL OR w.요양보호사 = 0 THEN NULL
            ELSE 1.0e0 * c.입소정원 / w.요양보호사 END AS 요양보호사당정원,
       CASE WHEN c.입소정원 = 0 OR w.간호인력 IS NULL OR w.간호인력 = 0 THEN NULL
            ELSE 1.0e0 * c.입소정원 / w.간호인력 END AS 간호인력당정원
FROM (
    SELECT p.기관코드, SUM(p.정원) AS 입소정원
    FROM 요양기관_정원 p
    JOIN 요양기관유형 t ON t.유형코드 = p.유형코드 AND t.입소여부 = 1
    GROUP BY p.기관코드
) c
LEFT JOIN (
    SELECT i.기관코드, SUM(i.요양보호사) AS 요양보호사, SUM(i.간호사 + i.간호조무사) AS 간호인력
    FROM 요양기관_인력 i
    JOIN 요양기관유형 t ON t.유형코드 = i.유형코드 AND t.입소여부 = 1
    GROUP BY i.기관코드
) w ON w.기관코드 = c.기관코드;
--
-- v_시군구_요양공급 (P30, P31)
--   시군구마다 입소시설(입소 유형 정원이 있는 기관) 수와 정원. 시군구가 안 붙은 기관은 어느 시군구에도 들어가지 않는다.
--   평가정원_2025 = 현재 정기 등급이 2025년 평가인 기관의 정원, A정원_2025 = 그중 A등급 정원. A정원비율 = A정원_2025 / 평가정원_2025(2021년 평가는 섞지 않는다).
--   평가없음정원비율 = 현재 정기 등급이 없는 기관의 정원 / 입소정원(2021년 등 이전 주기 평가가 있는 기관은 평가 있음으로 본다).
--   고령천명당정원 = 1000 x 입소정원 / 인구.고령인구수, 총인구천명당정원도 같은 꼴(가장 최근 통계연월). 고령인구수가 NULL이거나 0이면 NULL이다.
--   요양병원1등급수 = 종별 28(요양병원)이고 평가항목 10 등급이 1인 병원 수.
--   대응누락 = 같은 시도에 입소시설인데 시군구를 찾지 못한 기관이 있음. 그 시도의 시군구는 순위에서 뺀다.
CREATE OR REPLACE VIEW v_시군구_요양공급 AS
SELECT g.시군구코드,
       COALESCE(k.입소시설수, 0) AS 입소시설수,
       COALESCE(k.입소정원, 0) AS 입소정원,
       COALESCE(k.평가정원_2025, 0) AS 평가정원_2025,
       COALESCE(k.A정원_2025, 0) AS A정원_2025,
       CASE WHEN COALESCE(k.평가정원_2025, 0) = 0 THEN NULL
            ELSE 1.0e0 * k.A정원_2025 / k.평가정원_2025 END AS A정원비율,
       CASE WHEN COALESCE(k.입소정원, 0) = 0 THEN NULL
            ELSE 1.0e0 * k.평가없음정원 / k.입소정원 END AS 평가없음정원비율,
       CASE WHEN p.고령인구수 IS NULL OR p.고령인구수 = 0 THEN NULL
            ELSE 1000.0e0 * COALESCE(k.입소정원, 0) / p.고령인구수 END AS 고령천명당정원,
       CASE WHEN p.총인구수 IS NULL OR p.총인구수 = 0 THEN NULL
            ELSE 1000.0e0 * COALESCE(k.입소정원, 0) / p.총인구수 END AS 총인구천명당정원,
       COALESCE(h.병원수, 0) AS 요양병원1등급수,
       (m.시도코드 IS NOT NULL) AS 대응누락
FROM 시군구 g
LEFT JOIN (
    SELECT o.시군구코드,
           COUNT(*) AS 입소시설수,
           SUM(r.입소정원) AS 입소정원,
           SUM(CASE WHEN c.평가연도 = 2025 THEN r.입소정원 ELSE 0 END) AS 평가정원_2025,
           SUM(CASE WHEN c.평가연도 = 2025 AND c.등급 = 'A' THEN r.입소정원 ELSE 0 END) AS A정원_2025,
           SUM(CASE WHEN c.기관코드 IS NULL THEN r.입소정원 ELSE 0 END) AS 평가없음정원
    FROM 요양기관 o
    JOIN v_요양원_인력비율 r ON r.기관코드 = o.기관코드
    LEFT JOIN v_요양원_현재등급 c ON c.기관코드 = o.기관코드
    WHERE o.시군구코드 IS NOT NULL
    GROUP BY o.시군구코드
) k ON k.시군구코드 = g.시군구코드
LEFT JOIN 인구 p ON p.시군구코드 = g.시군구코드 AND p.통계연월 = (SELECT MAX(통계연월) FROM 인구)
LEFT JOIN (
    SELECT b.시군구코드, COUNT(DISTINCT b.병원키) AS 병원수
    FROM 병원 b
    JOIN 병원_평가 e ON e.병원키 = b.병원키 AND e.항목코드 = '10' AND e.결과구분 = '등급' AND e.등급 = 1
    WHERE b.종별코드 = '28'
    GROUP BY b.시군구코드
) h ON h.시군구코드 = g.시군구코드
LEFT JOIN (
    SELECT DISTINCT o2.시도코드
    FROM 요양기관 o2
    JOIN v_요양원_인력비율 r2 ON r2.기관코드 = o2.기관코드
    WHERE o2.시군구코드 IS NULL AND o2.시도코드 IS NOT NULL
) m ON m.시도코드 = g.시도코드;
