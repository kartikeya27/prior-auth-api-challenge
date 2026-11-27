# ADR 010: Continuous Integration

## Context

The application must build and execute reliably
outside the developer's local environment.

Database migrations, business workflows and container
security require automated regression verification.

## Decision

Use GitHub Actions with an Ubuntu 24.04 runner
and Python 3.11.

Execute the workflow on:

- Pushes to main.
- Pull requests targeting main.
- Manual workflow dispatch.

Reuse the isolated PostgreSQL test runner.

Generate temporary database credentials and JWT
signing secrets independently for each CI execution.

Restrict repository permissions to read-only contents.

## Quality gates

- Python dependency consistency.
- Ruff linting.
- Ruff formatting.
- PostgreSQL integration tests.
- Migration downgrade and reapplication.
- Database schema consistency.
- Docker image build.
- Application liveness and readiness.
- JWT authentication and unauthorized access.
- Request correlation and cache protection.
- OpenAPI availability.
- Non-root container execution.
- Read-only root filesystem.
- Linux capability restrictions.
- No-new-privileges configuration.
- Python dependency vulnerability auditing.

Quality gate failures fail the workflow.

## Test isolation

CI creates its own PostgreSQL container.

The regression runner creates an additional
disposable database for each test execution.

No local development database is accessed.

CI containers, temporary volumes and credentials
are removed after workflow execution.

## Verification

First successful GitHub Actions workflow:

- Workflow: Prior Authorization API CI.
- Execution: 1.
- Branch: main.
- Commit: e054426.
- Duration: 1 minute and 53 seconds.
- Overall conclusion: success.

The preceding local regression execution verified
166 automated tests.

## Alternatives considered

### Local testing only

Rejected because local success does not establish
independent build reproducibility.

### SQLite integration testing

Rejected because PostgreSQL-specific constraints,
locking and triggers require PostgreSQL.

### Automatic production deployment

Not required by the engineering challenge.

## Limitations

GitHub Actions dependencies currently use
major-version tags rather than immutable commit SHAs.

Python dependency auditing detects known advisories,
not every possible security vulnerability.

Operating-system and container image vulnerability
scanning are not yet implemented.

CI validates synthetic data workflows only.

A successful CI execution does not establish
production security or HIPAA compliance.
