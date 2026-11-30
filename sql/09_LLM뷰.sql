-- 쓰임: P28 자연어 질문 조회
-- 09_LLM뷰.sql: LLM(자연어 질문 화면)이 읽을 수 있는 뷰 3개. CREATE OR REPLACE라 다시 실행해도 된다. 문장 끝 ;는 줄 끝에만 둔다(db.run_sql_file 분리 규칙).
-- 04_뷰.sql의 뷰 3개(v_시도별_1등급_인구대비, v_질환별_서울진료비율, v_빅5급병원)와 합쳐 LLM에 보이는 뷰는 6개다(db.LLM_VIEWS).
-- 사용자·관심병원 테이블은 어떤 뷰에도 넣지 않는다(개인 정보를 LLM과 읽기 전용 계정에서 떼어 두려고).
--
-- 1등급의 정의는 sql/질의/1_1등급찾기.sql, 04_뷰.sql과 같다.
--   (결과구분 = '등급' AND 등급 = 1) OR (항목코드 = '16' AND 결과구분 = '양호')
--
-- v_llm_병원: 병원 기본 정보. 종별·시군구·시도 이름을 미리 붙였다.
CREATE OR REPLACE VIEW v_llm_병원 AS
SELECT h.병원키, h.병원명, j.종별명, s.시도명, g.시군구명, h.주소, h.위도, h.경도
FROM 병원 h
JOIN 종별 j ON j.종별코드 = h.종별코드
JOIN 시군구 g ON g.시군구코드 = h.시군구코드
JOIN 시도 s ON s.시도코드 = g.시도코드;
--
-- v_llm_병원등급: 병원 x 평가항목의 공식 평가 결과. 일등급여부는 0 또는 1이다.
CREATE OR REPLACE VIEW v_llm_병원등급 AS
SELECT e.병원키, h.병원명, e.항목코드, a.항목명, e.결과구분, e.등급,
       CASE WHEN (e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호')
            THEN 1 ELSE 0 END AS 일등급여부
FROM 병원_평가 e
JOIN 병원 h ON h.병원키 = e.병원키
JOIN 평가항목 a ON a.항목코드 = e.항목코드;
--
-- v_llm_품질점수: 병원 품질 점수. 모델버전 행을 걸러 두지 않고 모델버전 열을 둔다(질문에서 모델버전을 고를 수 있게).
CREATE OR REPLACE VIEW v_llm_품질점수 AS
SELECT q.병원키, h.병원명, q.모델버전, q.원점수, q.축소점수, q.평가항목수,
       q.규모예측점수, q.잔차, q.숨은우수여부
FROM 병원품질점수 q
JOIN 병원 h ON h.병원키 = q.병원키;
