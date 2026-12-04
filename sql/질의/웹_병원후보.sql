-- 웹 검색: 기준점에서 가까운 후보를 먼저 고른다. 화면의 정렬을 바꿔도 후보 집합은 같다.
WITH 기준점 AS (
    SELECT ST_SRID(POINT(%(lon)s, %(lat)s), 4326) AS 위치
    WHERE %(lat)s IS NOT NULL
    UNION ALL
    SELECT ST_SRID(POINT(대표경도, 대표위도), 4326)
    FROM 시군구 WHERE 시군구코드 = %(시군구코드)s
), 후보 AS (
    SELECT h.병원키, h.병원명, h.주소, h.위도, h.경도, h.전화번호, h.종별코드, e.항목코드, e.결과구분, e.등급,
           ST_Distance_Sphere(h.위치, 기준점.위치) / 1000 AS 거리_km
    FROM 병원_평가 e
    JOIN 병원 h ON h.병원키 = e.병원키
    CROSS JOIN 기준점
    WHERE e.항목코드 = %(항목코드)s AND 기준점.위치 IS NOT NULL
      AND (%(등급범위)s = 'all' OR (e.결과구분 = '등급' AND e.등급 = 1)
           OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
    HAVING 거리_km IS NOT NULL AND (%(반경_km)s IS NULL OR 거리_km <= %(반경_km)s)
    ORDER BY 거리_km, h.병원키
    LIMIT 20
)
SELECT c.병원키, c.병원명, j.종별명, c.주소, c.위도, c.경도, c.전화번호, c.거리_km, c.결과구분, c.등급,
       q.축소점수, q.규모예측점수, q.잔차, q.숨은우수여부, q.평가항목수,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r
          JOIN 병원_진료과목 d ON d.과목코드 = r.과목코드 AND d.병원키 = c.병원키
         WHERE r.항목코드 = c.항목코드 AND d.전문의수 >= 1) AS 필요과목_충족,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r WHERE r.항목코드 = c.항목코드) AS 필요과목_전체,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r
          JOIN 병원_장비 d ON d.장비코드 = r.장비코드 AND d.병원키 = c.병원키
         WHERE r.항목코드 = c.항목코드 AND d.대수 >= 1) AS 필요장비_충족,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r WHERE r.항목코드 = c.항목코드) AS 필요장비_전체
FROM 후보 c
JOIN 종별 j ON j.종별코드 = c.종별코드
LEFT JOIN 병원품질점수 q ON q.병원키 = c.병원키 AND q.모델버전 = %(모델버전)s
ORDER BY c.거리_km, c.병원키
