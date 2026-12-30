\set ON_ERROR_STOP on
-- Run once against the local postgres maintenance database.
SELECT version();
DO $$
BEGIN
 IF EXISTS (SELECT FROM pg_database WHERE datname='retaillens')
 OR EXISTS (SELECT FROM pg_roles WHERE rolname='retaillens_app') THEN
   RAISE EXCEPTION 'Name already in use. Inspect existing objects before continuing.';
 END IF;
END $$;
CREATE ROLE retaillens_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
CREATE DATABASE retaillens TEMPLATE template0;
\connect retaillens
BEGIN;
REVOKE ALL ON DATABASE retaillens FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE retaillens TO retaillens_app;
CREATE SCHEMA raw;
CREATE SCHEMA staging;
CREATE SCHEMA analytics;
GRANT USAGE ON SCHEMA raw, staging, analytics TO retaillens_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA raw, staging, analytics
  GRANT SELECT ON TABLES TO retaillens_app;
ALTER ROLE retaillens_app IN DATABASE retaillens SET search_path = pg_catalog, analytics;
COMMIT;
SET password_encryption = 'scram-sha-256';
\password retaillens_app
ALTER ROLE retaillens_app LOGIN;
