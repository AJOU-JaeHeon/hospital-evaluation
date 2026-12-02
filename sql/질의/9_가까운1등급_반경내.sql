-- 쓰임: P35 내 위치에서 가까운 1등급 병원 찾기(웹앱)
-- 1_1등급찾기.sql과 같은 행을 낸다. 다른 점은 거리를 시군구 대표 위치가 아니라 내 위치(위도, 경도)에서 잰다는 것이다.
-- 반경 선택: 먼저 위·경도 사각형으로 거르고(MBRContains, 공간 인덱스 sx_병원_위치 사용 후보) 정확한 구면 거리로 확인한다.
-- 사각형 반폭은 위도 111km당 1도, 경도는 위도의 cos로 보정한다. 위도는 ±90, 경도는 ±180으로 자르고 cos는 0.01 밑으로 내리지 않는다(극 근처에서 0으로 나누지 않게).
-- 점은 ST_SRID(POINT(경도, 위도), 4326)로 만들고 좌표는 바인딩 값이다. POINT 함수는 (x=경도, y=위도) 순서로 받는다. 이는 WKT POINT(위도 경도)와 SRID 4326 축 순서에서 같은 점이다.
-- 1등급 = 등급 1, 또는 항목 16(천식)의 양호. 필요과목 충족 = 전문의수 1 이상, 필요장비 충족 = 대수 1 이상.
-- 품질 점수는 LEFT JOIN이라 없는 병원은 NULL이다(종합병원급만 있다).
SELECT h.병원키, h.병원명, j.종별명, h.주소,
       ST_Distance_Sphere(h.위치, ST_SRID(POINT(%(lon)s, %(lat)s), 4326)) / 1000 AS 거리_km,
       q.축소점수,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r
          JOIN 병원_진료과목 d ON d.과목코드 = r.과목코드 AND d.병원키 = h.병원키
         WHERE r.항목코드 = e.항목코드 AND d.전문의수 >= 1) AS 필요과목_충족,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r WHERE r.항목코드 = e.항목코드) AS 필요과목_전체,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r
          JOIN 병원_장비 d ON d.장비코드 = r.장비코드 AND d.병원키 = h.병원키
         WHERE r.항목코드 = e.항목코드 AND d.대수 >= 1) AS 필요장비_충족,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r WHERE r.항목코드 = e.항목코드) AS 필요장비_전체
FROM 병원_평가 e
JOIN 병원 h
  ON MBRContains(
       ST_GeomFromText(CONCAT('POLYGON((',
           GREATEST(-90, LEAST(90, %(lat)s - (%(반경_km)s / 111.0))), ' ', GREATEST(-180, LEAST(180, %(lon)s - (%(반경_km)s / (111.0 * GREATEST(COS(RADIANS(%(lat)s)), 0.01))))), ',',
           GREATEST(-90, LEAST(90, %(lat)s + (%(반경_km)s / 111.0))), ' ', GREATEST(-180, LEAST(180, %(lon)s - (%(반경_km)s / (111.0 * GREATEST(COS(RADIANS(%(lat)s)), 0.01))))), ',',
           GREATEST(-90, LEAST(90, %(lat)s + (%(반경_km)s / 111.0))), ' ', GREATEST(-180, LEAST(180, %(lon)s + (%(반경_km)s / (111.0 * GREATEST(COS(RADIANS(%(lat)s)), 0.01))))), ',',
           GREATEST(-90, LEAST(90, %(lat)s - (%(반경_km)s / 111.0))), ' ', GREATEST(-180, LEAST(180, %(lon)s + (%(반경_km)s / (111.0 * GREATEST(COS(RADIANS(%(lat)s)), 0.01))))), ',',
           GREATEST(-90, LEAST(90, %(lat)s - (%(반경_km)s / 111.0))), ' ', GREATEST(-180, LEAST(180, %(lon)s - (%(반경_km)s / (111.0 * GREATEST(COS(RADIANS(%(lat)s)), 0.01))))),
           '))'), 4326),
       h.위치)
 AND h.병원키 = e.병원키
JOIN 종별 j ON j.종별코드 = h.종별코드
LEFT JOIN 병원품질점수 q ON q.병원키 = h.병원키 AND q.모델버전 = %(모델버전)s
WHERE e.항목코드 = %(항목코드)s
  AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
  AND ST_Distance_Sphere(h.위치, ST_SRID(POINT(%(lon)s, %(lat)s), 4326)) / 1000 <= %(반경_km)s
ORDER BY 거리_km, h.병원키
LIMIT %(limit)s
