-- 쓰임: P23 인덱스 생성·성능 측정 (인덱스 전 상태 만들기: 추가 인덱스 2개를 숨긴다)
-- 외래키 인덱스는 숨기지 않는다. MySQL은 외래키가 쓰는 인덱스를 지울 수 없고(오류 1553), 숨겨도 외래키 검사는 그 인덱스를 계속 쓴다.
-- 되돌리기: ALTER TABLE … ALTER INDEX … VISIBLE (분석/explain_비교.py가 finally에서 한다).
ALTER TABLE 병원_평가 ALTER INDEX ix_평가_항목등급 INVISIBLE;
ALTER TABLE 병원 ALTER INDEX sx_병원_위치 INVISIBLE;
