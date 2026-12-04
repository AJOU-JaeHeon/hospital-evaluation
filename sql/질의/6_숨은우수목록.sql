-- 쓰임: P27 대시보드 조회
-- 명세서 문장 41: 숨은우수여부가 참인 병원을 잔차 내림차순으로 낸다.
SELECT h.병원키, h.병원명, s.시도명, g.시군구명, j.종별명,
       q.축소점수, q.규모예측점수, q.잔차, q.평가항목수
FROM 병원품질점수 q
JOIN 병원 h ON h.병원키 = q.병원키
JOIN 시군구 g ON g.시군구코드 = h.시군구코드
JOIN 시도 s ON s.시도코드 = g.시도코드
JOIN 종별 j ON j.종별코드 = h.종별코드
WHERE q.모델버전 = %(모델버전)s AND q.숨은우수여부
ORDER BY q.잔차 DESC, h.병원키
