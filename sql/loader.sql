\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
 IF current_database() <> 'retaillens' OR current_user <> 'postgres' THEN
   RAISE EXCEPTION 'Unexpected database or administrator';
 END IF;
END $$;
CREATE ROLE retaillens_loader NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE retaillens TO retaillens_loader;
GRANT USAGE,CREATE ON SCHEMA raw,staging,analytics TO retaillens_loader;
ALTER ROLE retaillens_loader IN DATABASE retaillens SET search_path=pg_catalog;
SET LOCAL password_encryption='scram-sha-256';
\password retaillens_loader
ALTER ROLE retaillens_loader LOGIN;
COMMIT;
