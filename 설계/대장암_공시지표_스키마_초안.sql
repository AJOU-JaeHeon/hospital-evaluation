-- 대장암 공시 지표 3단계 설계 초안.
-- 기존 병원 및 평가항목 테이블에 시범 적재가 더하는 구조다.
-- 출처: 심평원 2022년 대장암 적정성 평가 2주기 1차 결과 보고서 및 공개 상세.

CREATE TABLE IF NOT EXISTS 평가_공시차수 (
  공시차수코드 VARCHAR(24) NOT NULL,
  항목코드 CHAR(2) NOT NULL,
  출처기관 VARCHAR(40) NOT NULL,
  원천평가코드 VARCHAR(12) NOT NULL,
  평가주기 SMALLINT UNSIGNED NOT NULL,
  평가차수 SMALLINT UNSIGNED NOT NULL,
  포털표시연도 SMALLINT UNSIGNED NOT NULL,
  진료시작일 DATE NOT NULL,
  진료종료일 DATE NOT NULL,
  평가안내URL VARCHAR(768) NOT NULL,
  PRIMARY KEY (공시차수코드),
  UNIQUE (출처기관, 원천평가코드, 평가주기, 평가차수),
  CHECK (평가주기 > 0 AND 평가차수 > 0),
  CHECK (진료시작일 <= 진료종료일),
  FOREIGN KEY (항목코드) REFERENCES 평가항목 (항목코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS 평가_공시지표정의 (
  공시차수코드 VARCHAR(24) NOT NULL,
  지표코드 VARCHAR(16) NOT NULL,
  대상군코드 VARCHAR(24) NOT NULL,
  정의판 SMALLINT UNSIGNED NOT NULL,
  지표명 VARCHAR(120) NOT NULL,
  평가영역 ENUM('과정','결과') NOT NULL,
  단위 CHAR(1) NOT NULL,
  평가방향 ENUM('높음','낮음') NOT NULL,
  분자정의 TEXT NOT NULL,
  분모정의 TEXT NOT NULL,
  적용및제외조건 TEXT NOT NULL,
  기관기준유형 ENUM('예측재입원율95상한'),
  정의출처URL VARCHAR(768) NOT NULL,
  PDF시작쪽 SMALLINT UNSIGNED NOT NULL,
  PDF종료쪽 SMALLINT UNSIGNED NOT NULL,
  PRIMARY KEY (공시차수코드, 지표코드, 대상군코드, 정의판),
  CHECK (정의판 > 0 AND 단위 = '%'),
  CHECK (PDF시작쪽 > 0 AND PDF시작쪽 <= PDF종료쪽),
  FOREIGN KEY (공시차수코드) REFERENCES 평가_공시차수 (공시차수코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS 평가_공시자료판 (
  공시차수코드 VARCHAR(24) NOT NULL,
  자료판번호 SMALLINT UNSIGNED NOT NULL,
  자료확인일 DATE NOT NULL,
  원본파일SHA256 VARBINARY(32) NOT NULL,
  범위설명 VARCHAR(160) NOT NULL,
  PRIMARY KEY (공시차수코드, 자료판번호),
  UNIQUE (공시차수코드, 원본파일SHA256),
  CHECK (자료판번호 > 0 AND OCTET_LENGTH(원본파일SHA256) = 32),
  FOREIGN KEY (공시차수코드) REFERENCES 평가_공시차수 (공시차수코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS 평가_공시판지표 (
  공시차수코드 VARCHAR(24) NOT NULL,
  자료판번호 SMALLINT UNSIGNED NOT NULL,
  지표코드 VARCHAR(16) NOT NULL,
  대상군코드 VARCHAR(24) NOT NULL,
  정의판 SMALLINT UNSIGNED NOT NULL,
  전체병원기준비율 DECIMAL(7,4),
  전체병원기준URL VARCHAR(768),
  PRIMARY KEY (공시차수코드, 자료판번호, 지표코드, 대상군코드),
  INDEX ix_공시판지표_정의 (공시차수코드, 지표코드, 대상군코드, 정의판),
  CHECK (
    (전체병원기준비율 IS NULL AND 전체병원기준URL IS NULL)
    OR (전체병원기준비율 IS NOT NULL AND 전체병원기준비율 BETWEEN 0 AND 100
        AND 전체병원기준URL IS NOT NULL AND CHAR_LENGTH(TRIM(전체병원기준URL)) > 0)
  ),
  FOREIGN KEY (공시차수코드, 자료판번호)
    REFERENCES 평가_공시자료판 (공시차수코드, 자료판번호) ON DELETE RESTRICT,
  FOREIGN KEY (공시차수코드, 지표코드, 대상군코드, 정의판)
    REFERENCES 평가_공시지표정의 (공시차수코드, 지표코드, 대상군코드, 정의판) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS 병원_공시평가 (
  공시차수코드 VARCHAR(24) NOT NULL,
  자료판번호 SMALLINT UNSIGNED NOT NULL,
  병원키 VARCHAR(100) NOT NULL,
  결과구분 ENUM('등급','등급제외','양호') NOT NULL,
  등급 TINYINT UNSIGNED,
  기관원문URL VARCHAR(768) NOT NULL,
  PRIMARY KEY (공시차수코드, 자료판번호, 병원키),
  INDEX ix_병원공시평가_병원 (병원키, 공시차수코드, 자료판번호),
  CHECK ((결과구분 = '등급' AND 등급 IS NOT NULL AND 등급 BETWEEN 1 AND 5)
         OR (결과구분 <> '등급' AND 등급 IS NULL)),
  CHECK (CHAR_LENGTH(TRIM(기관원문URL)) > 0),
  FOREIGN KEY (공시차수코드, 자료판번호)
    REFERENCES 평가_공시자료판 (공시차수코드, 자료판번호) ON DELETE RESTRICT,
  FOREIGN KEY (병원키) REFERENCES 병원 (병원키) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS 병원_공시지표 (
  공시차수코드 VARCHAR(24) NOT NULL,
  자료판번호 SMALLINT UNSIGNED NOT NULL,
  병원키 VARCHAR(100) NOT NULL,
  지표코드 VARCHAR(16) NOT NULL,
  대상군코드 VARCHAR(24) NOT NULL,
  공시상태 ENUM('공개','미제공','대상없음') NOT NULL,
  공시비율 DECIMAL(7,4),
  분자건수 INT UNSIGNED,
  대상건수 INT UNSIGNED,
  예측재입원율상한 DECIMAL(7,4),
  PRIMARY KEY (공시차수코드, 자료판번호, 병원키, 지표코드, 대상군코드),
  INDEX ix_병원공시지표_판지표 (공시차수코드, 자료판번호, 지표코드, 대상군코드),
  CHECK (
    (공시상태 = '공개' AND 공시비율 IS NOT NULL AND 공시비율 BETWEEN 0 AND 100)
    OR (공시상태 <> '공개' AND 공시비율 IS NULL)
  ),
  CHECK (분자건수 IS NULL OR 대상건수 IS NULL OR 분자건수 <= 대상건수),
  CHECK (대상건수 IS NULL OR 대상건수 > 0 OR 공시상태 = '대상없음'),
  CHECK (공시상태 <> '대상없음'
         OR ((대상건수 IS NULL OR 대상건수 = 0) AND (분자건수 IS NULL OR 분자건수 = 0))),
  CHECK (예측재입원율상한 IS NULL OR (공시상태 = '공개' AND 예측재입원율상한 BETWEEN 0 AND 100)),
  FOREIGN KEY (공시차수코드, 자료판번호, 병원키)
    REFERENCES 병원_공시평가 (공시차수코드, 자료판번호, 병원키) ON DELETE RESTRICT,
  FOREIGN KEY (공시차수코드, 자료판번호, 지표코드, 대상군코드)
    REFERENCES 평가_공시판지표 (공시차수코드, 자료판번호, 지표코드, 대상군코드) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
