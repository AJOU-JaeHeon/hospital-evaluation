-- 쓰임: P15 계정·DB 생성
-- 사용자가 root로 한 번 실행한다. __DB_PASSWORD__는 실행할 때 .env의 DB_PASSWORD로 바꿔 넣는다(이 파일에는 비밀번호를 적지 않는다).
CREATE DATABASE IF NOT EXISTS hospital CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS hospital_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS 'hospital_app'@'localhost' IDENTIFIED BY '__DB_PASSWORD__';
GRANT ALL PRIVILEGES ON hospital.* TO 'hospital_app'@'localhost';
GRANT ALL PRIVILEGES ON hospital_test.* TO 'hospital_app'@'localhost';
FLUSH PRIVILEGES;
