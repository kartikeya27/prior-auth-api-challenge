# Database Security and Runtime Permissions

## Purpose

Separate database schema management from normal
application operations.

The API should never require PostgreSQL superuser
or database ownership privileges.

## Database roles

| Role | Purpose |
|---|---|
| prior_auth_migration | Schema ownership and Alembic migrations |
| prior_auth_runtime | Restricted permission group, NOLOGIN |
| prior_auth_app | Application login inheriting runtime permissions |

The migration credentials must not be available
to the running API service.

## Provisioning

These instructions target a fresh, dedicated
deployment database.

Connect using an authorized database administrator.

Create the roles:

    CREATE ROLE prior_auth_migration
        LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;

    CREATE ROLE prior_auth_runtime NOLOGIN;

    CREATE ROLE prior_auth_app
        LOGIN INHERIT NOSUPERUSER NOCREATEDB
        NOCREATEROLE NOREPLICATION NOBYPASSRLS;

    GRANT prior_auth_runtime TO prior_auth_app;

Use the interactive psql password command to set
separate randomly generated passwords:

    \password prior_auth_migration
    \password prior_auth_app

Store the credentials in a secrets manager.

Create the dedicated database outside a transaction:

    CREATE DATABASE prior_auth
        OWNER prior_auth_migration;

Restrict database connectivity where appropriate.

    REVOKE CONNECT, TEMPORARY
        ON DATABASE prior_auth FROM PUBLIC;

    GRANT CONNECT ON DATABASE prior_auth
        TO prior_auth_app;

Connect as the migration owner and confirm it
can create objects in the public schema.

Configure DATABASE_URL using the migration credentials.

Apply the schema migrations:

    python -m alembic upgrade head

For synthetic demonstration environments only:

    python -m scripts.seed_data

Apply the restricted permission configuration
as the migration owner:

    psql -X -v ON_ERROR_STOP=1 \
        -f deploy/postgres/runtime_grants.sql

Configure the running API with the separate
prior_auth_app credentials.

Never execute synthetic seed scripts against
a real production healthcare database.

## Runtime permissions

The application can:

- Read authorized application tables.
- Insert authorization requests and procedures.
- Update workflow-related authorization columns.
- Update procedure decision columns.
- Insert and read audit events.
- Read the current Alembic migration revision.

The application cannot:

- Modify identity or coverage reference records.
- Change submitted patient associations.
- Modify original procedure units.
- Update or delete audit events.
- Delete authorization records.
- Disable database triggers.
- Create objects in the protected application schema.
- Modify the Alembic migration revision.

## Migration lifecycle

Apply future schema changes through the migration role.

Review new table and sequence permissions explicitly.

Update the readiness revision alongside schema changes.

Do not automatically grant unrestricted privileges
on future database objects.

## Verification

The local test suite verifies:

- Complete authorization workflow under restricted
  PostgreSQL permissions.
- Ten prohibited SQL operations.
- Independently authenticated runtime login.
- Runtime role administrative privileges are absent.
- Audit mutation rejected with SQLSTATE 42501.

## Limitations

Application-level RBAC remains responsible for
patient and practice authorization boundaries.

The runtime role has database-level read access
to application tables.

Database owners retain elevated capabilities.

The local Docker deployment still uses its original
development credentials.

The permission configuration has been tested against
local PostgreSQL, not a deployed Amazon RDS instance.
