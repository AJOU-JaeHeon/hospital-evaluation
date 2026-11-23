-- 쓰임: P20 빅5 입력
-- 07_빅5.sql: 비교기준병원 그룹 '빅5'. 출처: 04_설계/개발준비_점검.md 3절에서 사용자가 확정한 명단.
-- 병원키는 1.병원정보서비스(2026.9.) CSV에서 요양기관명이 아래 이름과 정확히 같고 종별코드가 01(상급종합)인 기관의 암호화요양기호다. 5건이 모두 1건씩 맞았다.
-- 병원명은 각 INSERT 바로 위 줄 주석이다(db.run_sql_file이 줄 끝 ;로 문장을 나눠 같은 줄 뒤 주석은 쓸 수 없다).
-- 서울대학교병원
INSERT INTO 비교기준병원 (그룹명, 병원키) VALUES ('빅5', 'JDQ4MTg4MSM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQ3OSQzNjE4MzIjODEjJDEjJDYjJDgz');
-- 삼성서울병원
INSERT INTO 비교기준병원 (그룹명, 병원키) VALUES ('빅5', 'JDQ4MTg4MSM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQxMyQzNjEwMDIjODEjJDEjJDIjJDgz');
-- 재단법인아산사회복지재단 서울아산병원
INSERT INTO 비교기준병원 (그룹명, 병원키) VALUES ('빅5', 'JDQ4MTg4MSM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQwMyQyNjE0ODEjNDEjJDEjJDQjJDgz');
-- 연세대학교의과대학세브란스병원
INSERT INTO 비교기준병원 (그룹명, 병원키) VALUES ('빅5', 'JDQ4MTg4MSM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQxIyQzIyQ5OSQyNjE0ODEjNjEjJDEjJDgjJDgz');
-- 학교법인가톨릭학원가톨릭대학교서울성모병원
INSERT INTO 비교기준병원 (그룹명, 병원키) VALUES ('빅5', 'JDQ4MTg4MSM1MSMkMSMkMCMkODkkMzgxMzUxIzExIyQyIyQzIyQwMCQyNjE4MzIjODEjJDEjJDIjJDgz');
