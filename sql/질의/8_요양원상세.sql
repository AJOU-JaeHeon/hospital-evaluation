-- 쓰임: P30 요양원 설명(Task 30)
-- 한 요양원의 근거 값. 8_요양원목록.sql과 같은 뷰에서 읽고 시군구 코드와 시도·시군구 이름을 더한다. 입소시설이 아니면 행이 없다.
SELECT o.기관코드, o.기관명, o.시군구코드, o.설립주체, s.시도명, g.시군구명,
       (SELECT GROUP_CONCAT(t.유형명 ORDER BY t.유형코드 SEPARATOR ', ')
          FROM 요양기관_정원 p JOIN 요양기관유형 t ON t.유형코드 = p.유형코드 AND t.입소여부 = 1
         WHERE p.기관코드 = o.기관코드) AS 유형명,
       r.입소정원, r.요양보호사당정원, r.간호인력당정원,
       c.평가연도, c.등급, c.이전주기, c.수시연도, c.수시등급,
       i.이력, i.연속A, i.변화
FROM 요양기관 o
JOIN v_요양원_인력비율 r ON r.기관코드 = o.기관코드
LEFT JOIN v_요양원_현재등급 c ON c.기관코드 = o.기관코드
LEFT JOIN v_요양원_등급이력 i ON i.기관코드 = o.기관코드
LEFT JOIN 시군구 g ON g.시군구코드 = o.시군구코드
LEFT JOIN 시도 s ON s.시도코드 = g.시도코드
WHERE o.기관코드 = %(기관코드)s
