CREATE DATABASE IF NOT EXISTS scheduler_test
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
GRANT ALL PRIVILEGES ON scheduler_test.* TO 'scheduler'@'%';
FLUSH PRIVILEGES;
