-- 쓰임: 명세서 문장 1~23 테이블 생성, 문장 46~57 장기요양 테이블 생성(설계/05_테이블명세서.csv 전부)
-- 01_DDL.sql: 30개 테이블(1~23: 병원 쪽, 24~30: 장기요양 쪽 7개, req-v4 Task 25). 설계/05_테이블명세서.csv(.md)를 한 테이블씩 옮겼다(교재 그림 8-50 형식).
-- 열 순서 = 명세서 행 순서. 부모 테이블 먼저. 추가 인덱스는 03_인덱스.sql(Task 11)에 둔다.
-- INDEX fk_<테이블>_<열> 20개(병원 쪽 15 + 장기요양 5)는 설계/06_물리적설계.md 2-1절·8-1절.
-- 기본키 맨 앞 열인 외래키와 기본키 앞 열과 같은 복합 외래키는 따로 두지 않는다.
-- 문장 끝 ;는 줄 끝에만 둔다(db.run_sql_file 분리 규칙).

CREATE TABLE 시도 (
  시도코드 CHAR(6) NOT NULL,
  시도명 VARCHAR(20) NOT NULL,
  PRIMARY KEY (시도코드),
  UNIQUE (시도명)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 시군구 (
  시군구코드 CHAR(6) NOT NULL,
  시도코드 CHAR(6) NOT NULL,
  시군구명 VARCHAR(30) NOT NULL,
  행정기관코드 CHAR(10),
  대표위도 DECIMAL(9,6),
  대표경도 DECIMAL(9,6),
  PRIMARY KEY (시군구코드),
  UNIQUE (행정기관코드),
  INDEX fk_시군구_시도코드 (시도코드),
  FOREIGN KEY (시도코드) REFERENCES 시도 (시도코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 인구 (
  시군구코드 CHAR(6) NOT NULL,
  통계연월 CHAR(6) NOT NULL,
  총인구수 INT NOT NULL,
  세대수 INT NOT NULL,
  고령인구수 INT,
  PRIMARY KEY (시군구코드, 통계연월),
  CHECK (총인구수 >= 0),
  CHECK (세대수 >= 0),
  CONSTRAINT chk_인구_고령인구수 CHECK (고령인구수 >= 0),
  FOREIGN KEY (시군구코드) REFERENCES 시군구 (시군구코드) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 종별 (
  종별코드 CHAR(2) NOT NULL,
  종별명 VARCHAR(20) NOT NULL,
  PRIMARY KEY (종별코드)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 병원 (
  병원키 VARCHAR(100) NOT NULL,
  병원명 VARCHAR(100) NOT NULL,
  종별코드 CHAR(2) NOT NULL,
  시군구코드 CHAR(6) NOT NULL,
  주소 VARCHAR(200),
  전화번호 VARCHAR(30),
  개설일 DATE,
  총의사수 INT NOT NULL DEFAULT 0,
  의과전문의수 INT NOT NULL DEFAULT 0,
  총병상수 INT NOT NULL DEFAULT 0,
  위도 DECIMAL(9,6) NOT NULL,
  경도 DECIMAL(9,6) NOT NULL,
  위치 POINT NOT NULL SRID 4326,
  PRIMARY KEY (병원키),
  CHECK (총의사수 >= 0),
  CHECK (의과전문의수 >= 0),
  CHECK (총병상수 >= 0),
  INDEX fk_병원_종별코드 (종별코드),
  INDEX fk_병원_시군구코드 (시군구코드),
  FOREIGN KEY (종별코드) REFERENCES 종별 (종별코드) ON DELETE RESTRICT,
  FOREIGN KEY (시군구코드) REFERENCES 시군구 (시군구코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 진료과목 (
  과목코드 CHAR(2) NOT NULL,
  과목명 VARCHAR(30) NOT NULL,
  PRIMARY KEY (과목코드),
  UNIQUE (과목명)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 병원_진료과목 (
  병원키 VARCHAR(100) NOT NULL,
  과목코드 CHAR(2) NOT NULL,
  전문의수 INT NOT NULL,
  PRIMARY KEY (병원키, 과목코드),
  CHECK (전문의수 >= 0),
  INDEX fk_병원_진료과목_과목코드 (과목코드),
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE,
  FOREIGN KEY (과목코드) REFERENCES 진료과목 (과목코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 장비 (
  장비코드 VARCHAR(10) NOT NULL,
  장비명 VARCHAR(50) NOT NULL,
  PRIMARY KEY (장비코드),
  UNIQUE (장비명)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 병원_장비 (
  병원키 VARCHAR(100) NOT NULL,
  장비코드 VARCHAR(10) NOT NULL,
  대수 INT NOT NULL,
  PRIMARY KEY (병원키, 장비코드),
  CHECK (대수 >= 0),
  INDEX fk_병원_장비_장비코드 (장비코드),
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE,
  FOREIGN KEY (장비코드) REFERENCES 장비 (장비코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 간호등급유형 (
  유형코드 CHAR(2) NOT NULL,
  유형명 VARCHAR(30) NOT NULL,
  PRIMARY KEY (유형코드)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 병원_간호등급 (
  병원키 VARCHAR(100) NOT NULL,
  유형코드 CHAR(2) NOT NULL,
  등급 VARCHAR(2) NOT NULL,
  PRIMARY KEY (병원키, 유형코드),
  CHECK (등급 IN ('1','2','3','4','5','6','A','S')),
  INDEX fk_병원_간호등급_유형코드 (유형코드),
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE,
  FOREIGN KEY (유형코드) REFERENCES 간호등급유형 (유형코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 평가항목 (
  항목코드 CHAR(2) NOT NULL,
  항목명 VARCHAR(50) NOT NULL,
  PRIMARY KEY (항목코드),
  UNIQUE (항목명)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 병원_평가 (
  병원키 VARCHAR(100) NOT NULL,
  항목코드 CHAR(2) NOT NULL,
  결과구분 ENUM('등급','등급제외','양호') NOT NULL,
  등급 TINYINT,
  PRIMARY KEY (병원키, 항목코드),
  CHECK ((결과구분='등급' AND 등급 IS NOT NULL AND 등급 BETWEEN 1 AND 5) OR (결과구분<>'등급' AND 등급 IS NULL)),
  INDEX fk_병원_평가_항목코드 (항목코드),
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE,
  FOREIGN KEY (항목코드) REFERENCES 평가항목 (항목코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 평가항목_필요과목 (
  항목코드 CHAR(2) NOT NULL,
  과목코드 CHAR(2) NOT NULL,
  근거 VARCHAR(100) NOT NULL,
  PRIMARY KEY (항목코드, 과목코드),
  INDEX fk_평가항목_필요과목_과목코드 (과목코드),
  FOREIGN KEY (항목코드) REFERENCES 평가항목 (항목코드) ON DELETE RESTRICT,
  FOREIGN KEY (과목코드) REFERENCES 진료과목 (과목코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 평가항목_필요장비 (
  항목코드 CHAR(2) NOT NULL,
  장비코드 VARCHAR(10) NOT NULL,
  근거 VARCHAR(100) NOT NULL,
  PRIMARY KEY (항목코드, 장비코드),
  INDEX fk_평가항목_필요장비_장비코드 (장비코드),
  FOREIGN KEY (항목코드) REFERENCES 평가항목 (항목코드) ON DELETE RESTRICT,
  FOREIGN KEY (장비코드) REFERENCES 장비 (장비코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 상병 (
  상병코드 CHAR(3) NOT NULL,
  상병명 VARCHAR(50) NOT NULL,
  항목코드 CHAR(2) NOT NULL,
  PRIMARY KEY (상병코드),
  INDEX fk_상병_항목코드 (항목코드),
  FOREIGN KEY (항목코드) REFERENCES 평가항목 (항목코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 질병통계 (
  상병코드 CHAR(3) NOT NULL,
  시도코드 CHAR(6) NOT NULL,
  연도 SMALLINT NOT NULL,
  환자수 INT NOT NULL,
  내원일수 BIGINT NOT NULL,
  요양급여비용_천원 BIGINT NOT NULL,
  PRIMARY KEY (상병코드, 시도코드, 연도),
  CHECK (환자수 >= 0),
  CHECK (내원일수 >= 0),
  CHECK (요양급여비용_천원 >= 0),
  INDEX fk_질병통계_시도코드 (시도코드),
  FOREIGN KEY (상병코드) REFERENCES 상병 (상병코드) ON DELETE CASCADE,
  FOREIGN KEY (시도코드) REFERENCES 시도 (시도코드) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 질병통계_전국 (
  상병코드 CHAR(3) NOT NULL,
  연도 SMALLINT NOT NULL,
  환자수 INT NOT NULL,
  내원일수 BIGINT NOT NULL,
  요양급여비용_천원 BIGINT NOT NULL,
  PRIMARY KEY (상병코드, 연도),
  CHECK (환자수 >= 0),
  CHECK (내원일수 >= 0),
  CHECK (요양급여비용_천원 >= 0),
  FOREIGN KEY (상병코드) REFERENCES 상병 (상병코드) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 사용자 (
  사용자번호 INT NOT NULL AUTO_INCREMENT,
  이름 VARCHAR(30) NOT NULL,
  거주시군구코드 CHAR(6) NOT NULL,
  PRIMARY KEY (사용자번호),
  INDEX fk_사용자_거주시군구코드 (거주시군구코드),
  FOREIGN KEY (거주시군구코드) REFERENCES 시군구 (시군구코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 관심병원 (
  사용자번호 INT NOT NULL,
  병원키 VARCHAR(100) NOT NULL,
  등록일 DATE NOT NULL DEFAULT (CURRENT_DATE),
  메모 VARCHAR(200),
  PRIMARY KEY (사용자번호, 병원키),
  INDEX fk_관심병원_병원키 (병원키),
  FOREIGN KEY (사용자번호) REFERENCES 사용자 (사용자번호) ON DELETE CASCADE,
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 비교기준병원 (
  그룹명 VARCHAR(20) NOT NULL,
  병원키 VARCHAR(100) NOT NULL,
  PRIMARY KEY (그룹명, 병원키),
  INDEX fk_비교기준병원_병원키 (병원키),
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 병원품질점수 (
  병원키 VARCHAR(100) NOT NULL,
  모델버전 VARCHAR(20) NOT NULL,
  원점수 DOUBLE NOT NULL,
  축소점수 DOUBLE NOT NULL,
  평가항목수 TINYINT NOT NULL,
  규모예측점수 DOUBLE,
  잔차 DOUBLE,
  숨은우수여부 BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (병원키, 모델버전),
  CHECK (평가항목수 >= 0),
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 품질모델_항목 (
  모델버전 VARCHAR(20) NOT NULL,
  항목코드 CHAR(2) NOT NULL,
  항목평균 DOUBLE NOT NULL,
  요인가중치 DOUBLE NOT NULL,
  PRIMARY KEY (모델버전, 항목코드),
  INDEX fk_품질모델_항목_항목코드 (항목코드),
  FOREIGN KEY (항목코드) REFERENCES 평가항목 (항목코드) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ===== 장기요양(req-v4, 문장 46~57). 원천: 건보공단 시설별 현황 엑셀, 평가 API =====
CREATE TABLE 요양기관유형 (
  유형코드 CHAR(3) NOT NULL,
  유형명 VARCHAR(40) NOT NULL,
  입소여부 BOOLEAN NOT NULL,
  PRIMARY KEY (유형코드)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 요양기관 (
  기관코드 CHAR(11) NOT NULL,
  기관명 VARCHAR(100) NOT NULL,
  시도코드 CHAR(6),
  시군구코드 CHAR(6),
  원본행정코드 CHAR(5),
  법정동명 VARCHAR(60),
  주소 VARCHAR(200),
  우편번호 CHAR(5),
  지정일자 DATE NOT NULL,
  설치신고일자 DATE NOT NULL,
  설립주체 VARCHAR(20),
  PRIMARY KEY (기관코드),
  INDEX fk_요양기관_시도코드 (시도코드),
  INDEX fk_요양기관_시군구코드 (시군구코드),
  FOREIGN KEY (시도코드) REFERENCES 시도 (시도코드) ON DELETE RESTRICT,
  FOREIGN KEY (시군구코드) REFERENCES 시군구 (시군구코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 요양기관_정원 (
  기관코드 CHAR(11) NOT NULL,
  유형코드 CHAR(3) NOT NULL,
  정원 INT NOT NULL,
  PRIMARY KEY (기관코드, 유형코드),
  CHECK (정원 >= 0),
  INDEX fk_요양기관_정원_유형코드 (유형코드),
  FOREIGN KEY (기관코드) REFERENCES 요양기관 (기관코드) ON DELETE CASCADE,
  FOREIGN KEY (유형코드) REFERENCES 요양기관유형 (유형코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 요양기관_인력 (
  기관코드 CHAR(11) NOT NULL,
  유형코드 CHAR(3) NOT NULL,
  시설장 INT NOT NULL,
  사무국장 INT NOT NULL,
  사회복지사 INT NOT NULL,
  의사_전임 INT NOT NULL,
  의사_촉탁 INT NOT NULL,
  간호사 INT NOT NULL,
  간호조무사 INT NOT NULL,
  치위생사 INT NOT NULL,
  물리치료사 INT NOT NULL,
  작업치료사 INT NOT NULL,
  요양보호사 INT NOT NULL,
  영양사 INT NOT NULL,
  기타 INT NOT NULL,
  PRIMARY KEY (기관코드, 유형코드),
  CHECK (시설장 >= 0),
  CHECK (사무국장 >= 0),
  CHECK (사회복지사 >= 0),
  CHECK (의사_전임 >= 0),
  CHECK (의사_촉탁 >= 0),
  CHECK (간호사 >= 0),
  CHECK (간호조무사 >= 0),
  CHECK (치위생사 >= 0),
  CHECK (물리치료사 >= 0),
  CHECK (작업치료사 >= 0),
  CHECK (요양보호사 >= 0),
  CHECK (영양사 >= 0),
  CHECK (기타 >= 0),
  INDEX fk_요양기관_인력_유형코드 (유형코드),
  FOREIGN KEY (기관코드) REFERENCES 요양기관 (기관코드) ON DELETE CASCADE,
  FOREIGN KEY (유형코드) REFERENCES 요양기관유형 (유형코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 요양기관_평가 (
  기관코드 CHAR(11) NOT NULL,
  평가구분 ENUM('정기','수시') NOT NULL,
  평가연도 SMALLINT NOT NULL,
  급여종류 VARCHAR(30) NOT NULL,
  평가일자 DATE NOT NULL,
  등급 CHAR(1) NOT NULL,
  총점 DECIMAL(5,2),
  원본판 CHAR(8) NOT NULL,
  PRIMARY KEY (기관코드, 평가구분, 평가연도, 급여종류),
  CHECK (등급 IN ('A','B','C','D','E')),
  FOREIGN KEY (기관코드) REFERENCES 요양기관 (기관코드) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 요양평가_영역점수 (
  기관코드 CHAR(11) NOT NULL,
  평가구분 ENUM('정기','수시') NOT NULL,
  평가연도 SMALLINT NOT NULL,
  급여종류 VARCHAR(30) NOT NULL,
  영역명 VARCHAR(20) NOT NULL,
  점수 DECIMAL(5,2) NOT NULL,
  PRIMARY KEY (기관코드, 평가구분, 평가연도, 급여종류, 영역명),
  FOREIGN KEY (기관코드, 평가구분, 평가연도, 급여종류) REFERENCES 요양기관_평가 (기관코드, 평가구분, 평가연도, 급여종류) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE 관심요양기관 (
  사용자번호 INT NOT NULL,
  기관코드 CHAR(11) NOT NULL,
  등록일 DATE NOT NULL DEFAULT (CURRENT_DATE),
  메모 VARCHAR(200),
  PRIMARY KEY (사용자번호, 기관코드),
  INDEX fk_관심요양기관_기관코드 (기관코드),
  FOREIGN KEY (사용자번호) REFERENCES 사용자 (사용자번호) ON DELETE CASCADE,
  FOREIGN KEY (기관코드) REFERENCES 요양기관 (기관코드) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
