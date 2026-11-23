-- 쓰임: P03 질환별 1등급 병원 찾기 (반경 선택)
-- 명세서 문장 25: 반경은 1, 10, 50, 100km 중에서 고른다.
-- 설계/06_물리적설계.md 2절: 먼저 위·경도 사각형으로 거르고(MBRContains, 공간 인덱스 sx_병원_위치 사용 후보),
-- 그 뒤 정확한 구면 거리 조건으로 확인한다. 사각형 반폭은 위도 111km당 1도로 잡아 실제 거리보다 조금 크게 둔다.
-- 경도 반폭은 위도의 cos로 보정한다. 점 순서는 (위도, 경도)이고 사각형은 반시계 방향이다.
-- 1등급 = 등급 1, 또는 항목 16(천식)의 양호.
SELECT h.병원키, h.병원명, j.종별명, h.주소,
       ST_Distance_Sphere(h.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 AS 거리_km,
       q.축소점수,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r
          JOIN 병원_진료과목 d ON d.과목코드 = r.과목코드 AND d.병원키 = h.병원키
         WHERE r.항목코드 = e.항목코드 AND d.전문의수 >= 1) AS 필요과목_충족,
       (SELECT COUNT(*) FROM 평가항목_필요과목 r WHERE r.항목코드 = e.항목코드) AS 필요과목_전체,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r
          JOIN 병원_장비 d ON d.장비코드 = r.장비코드 AND d.병원키 = h.병원키
         WHERE r.항목코드 = e.항목코드 AND d.대수 >= 1) AS 필요장비_충족,
       (SELECT COUNT(*) FROM 평가항목_필요장비 r WHERE r.항목코드 = e.항목코드) AS 필요장비_전체
FROM 시군구 g
JOIN 병원 h
  ON MBRContains(
       ST_GeomFromText(CONCAT('POLYGON((',
           g.대표위도 - %(반경_km)s / 111.0, ' ', g.대표경도 - %(반경_km)s / (111.0 * COS(RADIANS(g.대표위도))), ',',
           g.대표위도 + %(반경_km)s / 111.0, ' ', g.대표경도 - %(반경_km)s / (111.0 * COS(RADIANS(g.대표위도))), ',',
           g.대표위도 + %(반경_km)s / 111.0, ' ', g.대표경도 + %(반경_km)s / (111.0 * COS(RADIANS(g.대표위도))), ',',
           g.대표위도 - %(반경_km)s / 111.0, ' ', g.대표경도 + %(반경_km)s / (111.0 * COS(RADIANS(g.대표위도))), ',',
           g.대표위도 - %(반경_km)s / 111.0, ' ', g.대표경도 - %(반경_km)s / (111.0 * COS(RADIANS(g.대표위도))),
           '))'), 4326),
       h.위치)
JOIN 병원_평가 e ON e.병원키 = h.병원키 AND e.항목코드 = %(항목코드)s
JOIN 종별 j ON j.종별코드 = h.종별코드
LEFT JOIN 병원품질점수 q ON q.병원키 = h.병원키 AND q.모델버전 = %(모델버전)s
WHERE g.시군구코드 = %(시군구코드)s
  AND ((e.결과구분 = '등급' AND e.등급 = 1) OR (e.항목코드 = '16' AND e.결과구분 = '양호'))
  AND ST_Distance_Sphere(h.위치, ST_GeomFromText(CONCAT('POINT(', g.대표위도, ' ', g.대표경도, ')'), 4326)) / 1000 <= %(반경_km)s
ORDER BY 거리_km, h.병원키
LIMIT %(limit)s
