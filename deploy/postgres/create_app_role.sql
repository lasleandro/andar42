-- One-time bootstrap of a new environment's database, run as the server administrator (deploy/README.md).
-- Creates two login roles, neither superuser nor exempt from row-level security:
--   the owner role, which owns the application database and its tables and is used only by the migrations, and
--   the application role, which the API connects with. It owns nothing: the migrations grant it data access only, so
--   it cannot alter a table or turn row-level security off.
--
-- Inputs come from the environment, never from the command line (a container's command line is visible to anyone
-- who can read the container group):
--   ANDAR42_OWNER_ROLE       owner role name (default of the OpenTofu stack: andar42_owner)
--   ANDAR42_OWNER_PASSWORD   its password, the same value written to Key Vault as pg-owner-password
--   ANDAR42_APP_ROLE         application role name (default: andar42_app)
--   ANDAR42_APP_PASSWORD     its password, the same value written to Key Vault as pg-app-password
--   ANDAR42_DATABASE         application database (andar42db)
-- psql itself signs in as the administrator with PGHOST, PGUSER, PGPASSWORD, PGDATABASE=postgres and PGSSLMODE.

\set ON_ERROR_STOP on
\getenv owner_role ANDAR42_OWNER_ROLE
\getenv owner_password ANDAR42_OWNER_PASSWORD
\getenv app_role ANDAR42_APP_ROLE
\getenv app_password ANDAR42_APP_PASSWORD
\getenv app_database ANDAR42_DATABASE

CREATE ROLE :"owner_role" LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'owner_password';
CREATE ROLE :"app_role" LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'app_password';

-- PostgreSQL 16: changing an owner needs SET on the new owner role. Held only for the next statement.
GRANT :"owner_role" TO CURRENT_USER WITH INHERIT FALSE, SET TRUE;
ALTER DATABASE :"app_database" OWNER TO :"owner_role";
REVOKE :"owner_role" FROM CURRENT_USER;
GRANT CONNECT ON DATABASE :"app_database" TO :"app_role";

-- As owner of the database, the owner role also owns its public schema (pg_database_owner), where the migrations create
-- tables. The migrations grant the application role its data access (backend/migrations/env.py).
SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb
FROM pg_roles
WHERE rolname IN (:'owner_role', :'app_role')
ORDER BY rolname;
