-- 쓰임: P22 정규화 검증
-- 05_정규화검증.sql: 설계/04_정규화검증.md의 함수 종속과 무손실 분해를 실데이터로 센다. 문장마다 검사 이름과 위반수 한 행을 낸다.
-- 위반수는 모두 0이어야 한다. 문장 끝 ;는 줄 끝에만 둔다(run_checks가 db.run_sql_file과 같은 규칙으로 나눈다).
--
-- 2절 함수 종속: 코드 -> 이름
SELECT '진료과목: 과목코드별 이름 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 과목코드 FROM 진료과목 GROUP BY 과목코드 HAVING COUNT(DISTINCT 과목명) > 1) t;
SELECT '장비: 장비코드별 이름 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 장비코드 FROM 장비 GROUP BY 장비코드 HAVING COUNT(DISTINCT 장비명) > 1) t;
SELECT '간호등급유형: 유형코드별 이름 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 유형코드 FROM 간호등급유형 GROUP BY 유형코드 HAVING COUNT(DISTINCT 유형명) > 1) t;
SELECT '종별: 종별코드별 이름 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 종별코드 FROM 종별 GROUP BY 종별코드 HAVING COUNT(DISTINCT 종별명) > 1) t;
SELECT '평가항목: 항목코드별 이름 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 항목코드 FROM 평가항목 GROUP BY 항목코드 HAVING COUNT(DISTINCT 항목명) > 1) t;
SELECT '시도: 시도코드별 이름 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 시도코드 FROM 시도 GROUP BY 시도코드 HAVING COUNT(DISTINCT 시도명) > 1) t;
--
-- 3-4절 BCNF: 이름 -> 코드(이름이 UNIQUE인 후보키)
SELECT '진료과목: 과목명별 코드 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 과목명 FROM 진료과목 GROUP BY 과목명 HAVING COUNT(DISTINCT 과목코드) > 1) t;
SELECT '장비: 장비명별 코드 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 장비명 FROM 장비 GROUP BY 장비명 HAVING COUNT(DISTINCT 장비코드) > 1) t;
SELECT '평가항목: 항목명별 코드 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 항목명 FROM 평가항목 GROUP BY 항목명 HAVING COUNT(DISTINCT 항목코드) > 1) t;
SELECT '시도: 시도명별 코드 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 시도명 FROM 시도 GROUP BY 시도명 HAVING COUNT(DISTINCT 시도코드) > 1) t;
SELECT '시군구: 행정기관코드별 시군구 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 행정기관코드 FROM 시군구 WHERE 행정기관코드 IS NOT NULL GROUP BY 행정기관코드 HAVING COUNT(DISTINCT 시군구코드) > 1) t;
--
-- 2절 이행 종속: 병원 -> 시군구코드 -> 시도코드, 병원 -> 종별코드 -> 종별명
SELECT '병원->시군구->시도: 시군구별 시도 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 시군구코드 FROM 시군구 GROUP BY 시군구코드 HAVING COUNT(DISTINCT 시도코드) > 1) t;
SELECT '병원->시군구->시도: 병원별 시도 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT h.병원키 FROM 병원 h JOIN 시군구 g ON g.시군구코드 = h.시군구코드 GROUP BY h.병원키 HAVING COUNT(DISTINCT g.시도코드) > 1) t;
SELECT '병원->종별: 병원별 종별명 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT h.병원키 FROM 병원 h JOIN 종별 j ON j.종별코드 = h.종별코드 GROUP BY h.병원키 HAVING COUNT(DISTINCT j.종별명) > 1) t;
--
-- 상병 -> 항목코드(상병코드는 항목 하나에만 대응)
SELECT '상병: 상병별 평가항목 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 상병코드 FROM 상병 GROUP BY 상병코드 HAVING COUNT(DISTINCT 항목코드) > 1) t;
SELECT '상병: 평가항목에 없는 항목코드' AS 검사, COUNT(*) AS 위반수 FROM 상병 b LEFT JOIN 평가항목 a ON a.항목코드 = b.항목코드 WHERE a.항목코드 IS NULL;
--
-- 3-1절 1NF와 BCNF: 병원_평가의 결과구분과 등급
SELECT '병원_평가: 결과구분 등급인데 등급이 비었거나 1~5 밖' AS 검사, COUNT(*) AS 위반수 FROM 병원_평가 WHERE 결과구분 = '등급' AND (등급 IS NULL OR 등급 NOT BETWEEN 1 AND 5);
SELECT '병원_평가: 결과구분이 등급이 아닌데 등급이 있음' AS 검사, COUNT(*) AS 위반수 FROM 병원_평가 WHERE 결과구분 <> '등급' AND 등급 IS NOT NULL;
SELECT '병원_평가: 천식(16) 아닌 항목의 양호' AS 검사, COUNT(*) AS 위반수 FROM 병원_평가 WHERE 결과구분 = '양호' AND 항목코드 <> '16';
SELECT '병원_평가: (병원키, 항목코드)별 행 수 > 1' AS 검사, COUNT(*) AS 위반수 FROM (SELECT 병원키, 항목코드 FROM 병원_평가 GROUP BY 병원키, 항목코드 HAVING COUNT(*) > 1) t;
--
-- 3-2절 2NF: 병원 x 병원_진료과목 x 진료과목 무손실 분해. 조인 짝이 없는 행 수.
SELECT '병원_진료과목: 병원 짝이 없는 행' AS 검사, COUNT(*) AS 위반수 FROM 병원_진료과목 x LEFT JOIN 병원 h ON h.병원키 = x.병원키 WHERE h.병원키 IS NULL;
SELECT '병원_진료과목: 진료과목 짝이 없는 행' AS 검사, COUNT(*) AS 위반수 FROM 병원_진료과목 x LEFT JOIN 진료과목 k ON k.과목코드 = x.과목코드 WHERE k.과목코드 IS NULL;
SELECT '2NF 무손실: 병원 JOIN 병원_진료과목 JOIN 진료과목 행 수와 병원_진료과목 행 수의 차이' AS 검사, ABS(COUNT(*) - (SELECT COUNT(*) FROM 병원_진료과목)) AS 위반수 FROM 병원 h JOIN 병원_진료과목 x ON x.병원키 = h.병원키 JOIN 진료과목 k ON k.과목코드 = x.과목코드;
--
-- 3-3절 3NF: 병원 x 시군구 x 시도 무손실 분해. 조인 행 수는 병원 행 수와 같아야 한다.
SELECT '3NF 무손실: 병원 JOIN 시군구 JOIN 시도 행 수와 병원 행 수의 차이' AS 검사, ABS(COUNT(*) - (SELECT COUNT(*) FROM 병원)) AS 위반수 FROM 병원 h JOIN 시군구 g ON g.시군구코드 = h.시군구코드 JOIN 시도 s ON s.시도코드 = g.시도코드;
--
-- 3-5절 의도적 중복 일치 확인: 저장한 유도 값이 계산한 값과 같은지 센다. 같으면 0이다.
-- 병원.위치 = 위도·경도로 만든 점(소수 6자리까지 비교)
SELECT '의도적 중복 일치 확인: 병원.위치가 위도·경도와 다른 행' AS 검사, COUNT(*) AS 위반수 FROM 병원 WHERE ROUND(ST_Latitude(위치), 6) <> 위도 OR ROUND(ST_Longitude(위치), 6) <> 경도;
-- 시군구.대표위도·대표경도 = 그 시군구 병원 좌표의 중앙값(소수 6자리, 반올림 오차 허용 0.000002)
SELECT '의도적 중복 일치 확인: 시군구 대표위도·대표경도가 병원 좌표 중앙값과 다른 시군구' AS 검사, COUNT(*) AS 위반수
FROM 시군구 g
JOIN (
    SELECT 시군구코드, AVG(위도) AS 중앙위도
    FROM (
        SELECT 시군구코드, 위도, ROW_NUMBER() OVER (PARTITION BY 시군구코드 ORDER BY 위도) AS 순번, COUNT(*) OVER (PARTITION BY 시군구코드) AS 개수
        FROM 병원
    ) a
    WHERE 순번 IN (FLOOR((개수 + 1) / 2), FLOOR(개수 / 2) + 1)
    GROUP BY 시군구코드
) y ON y.시군구코드 = g.시군구코드
JOIN (
    SELECT 시군구코드, AVG(경도) AS 중앙경도
    FROM (
        SELECT 시군구코드, 경도, ROW_NUMBER() OVER (PARTITION BY 시군구코드 ORDER BY 경도) AS 순번, COUNT(*) OVER (PARTITION BY 시군구코드) AS 개수
        FROM 병원
    ) b
    WHERE 순번 IN (FLOOR((개수 + 1) / 2), FLOOR(개수 / 2) + 1)
    GROUP BY 시군구코드
) x ON x.시군구코드 = g.시군구코드
WHERE g.대표위도 IS NULL OR g.대표경도 IS NULL OR ABS(g.대표위도 - y.중앙위도) > 0.000002 OR ABS(g.대표경도 - x.중앙경도) > 0.000002;
-- 병원품질점수.잔차 = 축소점수 - 규모예측점수 (분석 전에는 행이 없어 0이다)
SELECT '의도적 중복 일치 확인: 병원품질점수.잔차가 축소점수-규모예측점수와 다른 행' AS 검사, COUNT(*) AS 위반수 FROM 병원품질점수 WHERE 규모예측점수 IS NOT NULL AND (잔차 IS NULL OR ABS(잔차 - (축소점수 - 규모예측점수)) > 0.000000001);
SELECT '의도적 중복 일치 확인: 평가항목수 5 미만인데 숨은우수여부가 참인 행' AS 검사, COUNT(*) AS 위반수 FROM 병원품질점수 WHERE 숨은우수여부 = TRUE AND 평가항목수 < 5;
