# ADR 009: Containerized Application Deployment

## Context

The prior authorization service must be reproducible
across development and deployment environments.

The application should be runnable on AWS without
requiring a complete cloud deployment for this project.

## Decision

Package FastAPI using a Python 3.11 slim Docker image.

Use Docker Compose for local application deployment
with PostgreSQL 16.

Preserve the existing PostgreSQL persistent volume.

Use an optional API profile to support both native
Python development and containerized execution.

Run the application using a non-root container user.

Configure a read-only root filesystem, dropped Linux
capabilities and no-new-privileges protection.

Inject credentials at runtime through environment
variables.

Exclude environment files, local credentials, logs
and database backups from the Docker build context.

Keep database migration execution separate from
application startup.

## Health checks

GET /health/live verifies application availability.

GET /health/ready verifies database connectivity
and the expected Alembic migration revision.

Readiness failures return HTTP 503 without exposing
database connection details.

## Networking

Host API endpoint: 127.0.0.1:8015

Host database endpoint: 127.0.0.1:55415

Container database endpoint: db:5432

Local services are exposed through loopback addresses.

## Alternatives considered

### Running Python directly on every environment

Retained for development but not selected as the
primary reproducible deployment approach.

### Automatically applying migrations at API startup

Rejected to avoid competing migration operations
when multiple application instances start.

### Kubernetes deployment

Not required for the current project scope.

Docker Compose provides a simpler local environment.

## Verification

- FastAPI Docker image built successfully.
- Both Docker Compose containers became healthy.
- Liveness and readiness endpoints returned HTTP 200.
- 166 automated regression tests passed.
- Migration downgrade and reapplication succeeded.
- Ruff linting and formatting passed.
- Alembic detected no schema drift.

## Limitations

The local environment uses synthetic data and
simulated JWT identity tokens.

Development database credentials are shared with
the local API container.

Production runtime and migration roles should
have separate database permissions.

The image currently includes development dependencies.

The readiness revision must be updated when a new
database migration is introduced.

Production TLS, secrets management, infrastructure
monitoring and AWS deployment remain outstanding.

This implementation is not represented as
HIPAA-compliant.
