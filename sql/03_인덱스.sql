-- 쓰임: P23 인덱스 생성·성능 측정
-- 03_인덱스.sql: 추가 인덱스 2개. 이름과 대상은 설계/06_물리적설계.md 2-2절 그대로다. 외래키 인덱스는 01_DDL.sql에 있다.
-- 문장 끝 ;는 줄 끝에만 둔다(db.run_sql_file 분리 규칙).
CREATE INDEX ix_평가_항목등급 ON 병원_평가 (항목코드, 결과구분, 등급);
CREATE SPATIAL INDEX sx_병원_위치 ON 병원 (위치);
