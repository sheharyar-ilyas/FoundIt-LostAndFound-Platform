-- Run as a MySQL administrator (MySQL Workbench or the mysql command line).
-- STEP 1: change every 'replace_this_password' below to your own password.
--         Use the SAME password in DATABASE_URL inside your .env file.

CREATE DATABASE IF NOT EXISTS findit
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'findit'@'localhost' IDENTIFIED BY 'replace_this_password';
GRANT ALL PRIVILEGES ON findit.* TO 'findit'@'localhost';

-- Some MySQL setups treat TCP connections to 127.0.0.1 as a different host,
-- so the same user is also created for 127.0.0.1.
CREATE USER IF NOT EXISTS 'findit'@'127.0.0.1' IDENTIFIED BY 'replace_this_password';
GRANT ALL PRIVILEGES ON findit.* TO 'findit'@'127.0.0.1';

FLUSH PRIVILEGES;

-- STEP 2: create the tables, using ONE of these:
--   a) python -m flask --app run.py init-db      (recommended)
--   b) run sql/schema.sql in MySQL Workbench
