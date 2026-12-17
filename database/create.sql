-- Run as a local MySQL administrator. Configure a database user separately.
-- Store credentials only in backend/.env.
-- Missing tables are created by: python -m flask --app app init-db (no sample prices).
CREATE DATABASE IF NOT EXISTS tripmind CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
