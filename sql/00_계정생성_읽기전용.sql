-- 쓰임: P28 읽기 전용 계정 생성
-- 사용자가 root로 한 번 실행한다. __DB_READER_PASSWORD__는 실행할 때 .env의 DB_READER_PASSWORD로 바꿔 넣는다(이 파일에는 비밀번호를 적지 않는다).
-- 실행 전에 hospital과 hospital_test 양쪽에 뷰 8개가 있어야 한다. MySQL은 없는 뷰에 대한 표 단위 GRANT를 허용하지 않는다.
--   hospital: 적재/적재_실행.py가 04_뷰.sql과 09_LLM뷰.sql을 적용한다(또는 두 파일을 직접 적용한다).
--   hospital_test: 시험(pytest)을 한 번 돌리면 schema_db가 만든다.
-- 8개 = 병원 쪽 6개 + 요양원 뷰 2개(v_llm_요양원, v_llm_시군구_요양공급, 09_LLM뷰.sql).
-- 권한은 SELECT와 SHOW VIEW만이다. 둘 다 데이터를 바꾸지 못한다. SHOW VIEW만으로는 뷰의 EXPLAIN이 되지 않는다.
--   뷰 밑 테이블 권한이 없어서다(2026-12-01 확인: 오류 1345. 앱은 이 오류를 잡아 안내 문구를 보인다).
-- 표 단위 권한은 DROP DATABASE 뒤에도 mysql.tables_priv에 남는다(2026-12-01 확인: 시험이 hospital_test를 지우고 다시 만든 뒤에도 읽기 전용 시험 8개가 통과했다).
CREATE USER IF NOT EXISTS 'hospital_reader'@'localhost' IDENTIFIED BY '__DB_READER_PASSWORD__';
GRANT SELECT, SHOW VIEW ON hospital.v_llm_병원 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_llm_병원등급 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_llm_품질점수 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_시도별_1등급_인구대비 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_질환별_서울진료비율 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_빅5급병원 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_llm_요양원 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital.v_llm_시군구_요양공급 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_llm_병원 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_llm_병원등급 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_llm_품질점수 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_시도별_1등급_인구대비 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_질환별_서울진료비율 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_빅5급병원 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_llm_요양원 TO 'hospital_reader'@'localhost';
GRANT SELECT, SHOW VIEW ON hospital_test.v_llm_시군구_요양공급 TO 'hospital_reader'@'localhost';
FLUSH PRIVILEGES;
