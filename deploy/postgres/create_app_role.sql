-- One-time bootstrap of a new environment's database, run as the server administrator (deploy/README.md).
-- Creates the application's login role and makes it the owner of the application database, so the migrations that
-- startup.sh runs as that role can create the schema. The role is NOSUPERUSER and NOBYPASSRLS: the tables use
-- FORCE ROW LEVEL SECURITY, so their policies apply to it even as owner.
--
-- Inputs come from the environment, never from the command line (a container's command line is visible to anyone
-- who can read the container group):
--   ANDAR42_APP_ROLE       role name (default of the OpenTofu stack: andar42_app)
--   ANDAR42_APP_PASSWORD   its password, the same value written to Key Vault as pg-app-password
--   ANDAR42_DATABASE       application database (andar42db)
-- psql itself signs in as the administrator with PGHOST, PGUSER, PGPASSWORD, PGDATABASE=postgres and PGSSLMODE.

\set ON_ERROR_STOP on
\getenv app_role ANDAR42_APP_ROLE
\getenv app_password ANDAR42_APP_PASSWORD
\getenv app_database ANDAR42_DATABASE

CREATE ROLE :"app_role" LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'app_password';

-- PostgreSQL 16: changing an owner needs SET on the new owner role. Held only for the next statement.
GRANT :"app_role" TO CURRENT_USER WITH INHERIT FALSE, SET TRUE;
ALTER DATABASE :"app_database" OWNER TO :"app_role";
REVOKE :"app_role" FROM CURRENT_USER;

-- As owner of the database the role also owns its public schema (pg_database_owner), where the migrations create tables.
SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb
FROM pg_roles
WHERE rolname = :'app_role';
