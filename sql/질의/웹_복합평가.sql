-- 선택한 공시 항목 중 하나라도 결과가 있는 병원을 비교한다. 진료 능력이나 치료 결과를 추정하지 않는다.
WITH 선택항목 AS (
    SELECT 선택.* FROM JSON_TABLE(%(선택항목)s, '$[*]' COLUMNS (
        순서 FOR ORDINALITY, 항목코드 CHAR(2) PATH '$'
    )) AS 선택
), 기준점 AS (
    SELECT ST_SRID(POINT(%(lon)s, %(lat)s), 4326) AS 위치 WHERE %(lat)s IS NOT NULL
    UNION ALL
    SELECT ST_SRID(POINT(대표경도, 대표위도), 4326) FROM 시군구 WHERE 시군구코드 = %(시군구코드)s
), 병원별 AS (
    SELECT e.병원키, SUM((e.결과구분 = '등급' AND e.등급 = 1)
                         OR (e.항목코드 = '16' AND e.결과구분 = '양호')) AS 충족수,
           MAX(a.순서 = 1 AND e.결과구분 <> '등급제외') AS 첫항목확인
    FROM 선택항목 a JOIN 병원_평가 e ON e.항목코드 = a.항목코드
    GROUP BY e.병원키
), 거리후보 AS (
    SELECT p.병원키, p.충족수,
           CASE WHEN p.충족수 = %(항목수)s THEN 0 WHEN p.첫항목확인 THEN 1 ELSE 2 END AS 후보군,
           COALESCE(h.시군구코드 = %(시군구코드)s, FALSE) AS 선택지역,
           ST_Distance_Sphere(h.위치, 기준점.위치) / 1000 AS 거리_km
    FROM 병원별 p JOIN 병원 h ON h.병원키 = p.병원키 CROSS JOIN 기준점
    WHERE 기준점.위치 IS NOT NULL
    HAVING 거리_km IS NOT NULL AND (%(반경_km)s IS NULL OR 거리_km <= %(반경_km)s)
), 순위후보 AS (
    SELECT d.*, ROW_NUMBER() OVER (
        PARTITION BY 후보군 ORDER BY 선택지역 DESC, 충족수 DESC, 거리_km, 병원키
    ) AS 순번
    FROM 거리후보 d
), 후보 AS (
    -- 일부 결과가 한 평가항목에 몰려도 다른 후보를 함께 보여준다.
    SELECT * FROM 순위후보
    ORDER BY (순번 <= CASE WHEN 후보군 = 0 THEN 10 ELSE 5 END) DESC, 후보군, 순번
    LIMIT 20
)
SELECT h.병원키, h.병원명, h.주소, h.위도, h.경도, h.전화번호, h.종별코드, j.종별명,
       c.충족수, c.선택지역, c.거리_km, a.항목코드, e.결과구분, e.등급
FROM 후보 c
JOIN 병원 h ON h.병원키 = c.병원키
JOIN 종별 j ON j.종별코드 = h.종별코드
CROSS JOIN 선택항목 a
LEFT JOIN 병원_평가 e ON e.병원키 = h.병원키 AND e.항목코드 = a.항목코드
ORDER BY c.후보군, c.순번, a.순서
