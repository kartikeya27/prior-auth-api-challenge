# Prior Authorization API

[![CI](https://github.com/kartikeya27/prior-auth-api-challenge/actions/workflows/ci.yml/badge.svg)](https://github.com/kartikeya27/prior-auth-api-challenge/actions/workflows/ci.yml)

A healthcare prior authorization backend built with Python,
FastAPI and PostgreSQL for the Oxbridge Health engineering
challenge.

The service supports provider submissions, member visibility,
reviewer workflows, administrative oversight and auditable
authorization decisions.

Only synthetic data is used.

## Highlights

- Role-based REST API for four distinct user groups.
- Patient and practice-level authorization boundaries.
- Timezone-aware service date validation.
- Procedure-level approval and denial.
- Transactional reviewer claiming and reassignment.
- Reviewer conflict-of-interest prevention.
- Immutable finalized decisions.
- Append-only business audit history.
- Privacy-conscious operational logging.
- Restricted PostgreSQL runtime permissions.
- Dockerized application with readiness checks.
- Automated GitHub Actions quality gates.
- AWS deployment guidance.
- 178 passing automated tests in the latest verified
  local regression execution.

## Technology stack

| Component | Technology |
|---|---|
| Language | Python 3.11 |
| API framework | FastAPI |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Validation | Pydantic |
| Authentication | PyJWT |
| Testing | Pytest and HTTPX |
| Code quality | Ruff |
| Containerization | Docker Compose |
| Continuous integration | GitHub Actions |
| Dependency auditing | pip-audit |
| AWS deployment target | ECS Fargate and RDS |

## Quick start

### Prerequisites

- Git.
- Docker with Docker Compose v2 or compatible version.
- Python 3.11 for local development and credential setup.
- Access to this private repository.

### 1. Clone the repository

```bash
git clone git@github.com:kartikeya27/prior-auth-api-challenge.git
cd prior-auth-api-challenge
```

### 2. Generate local credentials

Run this only if a local .env file does not exist.

```bash
python3 - <<'PY'
import secrets
from pathlib import Path

password = secrets.token_hex(24)
jwt_secret = secrets.token_hex(32)

lines = [
    "POSTGRES_DB=prior_auth",
    "POSTGRES_USER=prior_auth",
    f"POSTGRES_PASSWORD={password}",
    (
        "DATABASE_URL=postgresql+psycopg://"
        f"prior_auth:{password}"
        "@127.0.0.1:55415/prior_auth"
    ),
    f"JWT_SECRET={jwt_secret}",
]

path = Path(".env")

try:
    with path.open("x") as file:
        path.chmod(0o600)
        file.write("\n".join(lines) + "\n")
except FileExistsError:
    print("Existing .env preserved.")
else:
    print("Local credentials generated.")
PY
```

Do not commit the .env file or regenerate database
credentials for an existing PostgreSQL volume.

See .env.example for the required configuration.

### 3. Start PostgreSQL

```bash
docker compose up -d --wait db
```

### 4. Build the API image

```bash
docker compose --profile api build api
```

### 5. Apply database migrations

```bash
docker compose --profile api run --rm \
  api python -m alembic upgrade head
```

### 6. Load synthetic reference data

```bash
docker compose --profile api run --rm \
  api python -m scripts.seed_data
```

### 7. Start FastAPI

```bash
docker compose --profile api up -d --wait api
```

### 8. Verify the application

```bash
docker compose --profile api ps

curl -fsS http://127.0.0.1:8015/health/live

curl -fsS http://127.0.0.1:8015/health/ready
```

Expected responses:

```json
{"status":"ok"}
```

```json
{"status":"ready"}
```

Ensure ports 8015 and 55415 are available before
starting a fresh deployment.

## API documentation

For external provider integrations, see the
[Partner API Integration Guide](docs/partner-api-guide.md).

Once the application is running:

| Resource | URL |
|---|---|
| Swagger UI | http://127.0.0.1:8015/docs |
| ReDoc | http://127.0.0.1:8015/redoc |
| OpenAPI JSON | http://127.0.0.1:8015/openapi.json |
| Liveness | http://127.0.0.1:8015/health/live |
| Readiness | http://127.0.0.1:8015/health/ready |

## Synthetic identities

| User ID | Role | Association |
|---|---|---|
| member-001 | Member | Member 1 |
| member-002 | Member | Member 2 |
| member-003 | Member | Member 3 |
| provider-east | Provider | East practice |
| provider-hawaii | Provider | Hawaii practice |
| reviewer-001 | Reviewer | No seeded treatment conflict |
| reviewer-002 | Reviewer | Treats member 1 |
| admin-001 | Operations admin | Administrative access |

Members 1 and 2 have synthetic coverage from
January 1, 2025 through December 31, 2028.

Member 3 has expired synthetic coverage.

The East practice is linked to members 1 and 3.

The Hawaii practice is linked to member 2.

## Authentication

The project simulates an external identity provider.

Generate a short-lived demo token:

```bash
TOKEN=$(docker compose --profile api exec -T api \
  python -m scripts.issue_token provider-east)
```

Verify the caller:

```bash
curl -fsS http://127.0.0.1:8015/v1/me \
  -H "Authorization: Bearer $TOKEN"
```

Remove the token from the shell when finished:

```bash
unset TOKEN
```

Tokens use HS256 signing with issuer, audience
and expiration validation.

The API resolves trusted role and membership
information from PostgreSQL.

The token generation command is for synthetic
development and demonstration environments only.

There is no public login or token issuance endpoint.

## System architecture

```mermaid
flowchart TD
    Client["API clients"]
    API["FastAPI modular monolith"]
    Auth["Authentication and RBAC"]
    Provider["Provider module"]
    Member["Member module"]
    Reviewer["Reviewer module"]
    Admin["Operations admin module"]
    DB["PostgreSQL 16"]
    Audit["Append-only audit events"]
    Logs["Structured operational logs"]

    Client --> API
    API --> Auth
    Auth --> Provider
    Auth --> Member
    Auth --> Reviewer
    Auth --> Admin

    Provider --> DB
    Member --> DB
    Reviewer --> DB
    Admin --> DB

    DB --> Audit
    API --> Logs
```

The modular monolith keeps role-specific API contracts
separate while sharing database transactions,
authentication and domain infrastructure.

It avoids distributed transaction complexity for
the current scope.

## Authorization lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: Provider submits
    pending --> in_review: Reviewer claims
    in_review --> in_review: Admin reassigns
    in_review --> decided: Reviewer finalizes
    decided --> [*]
```

Each procedure receives an individual decision.

The request outcome is derived from all procedure
decisions:

- approved
- denied
- partially_approved

Final decisions cannot be changed through the API.

Database triggers protect finalized records from
ordinary SQL modifications.

Appeals and retroactive review are outside scope.

## API overview

### Identity and health

| Method | Endpoint |
|---|---|
| GET | /v1/me |
| GET | /health/live |
| GET | /health/ready |

### Provider

| Method | Endpoint |
|---|---|
| POST | /v1/provider/requests |
| GET | /v1/provider/requests |
| GET | /v1/provider/requests/{request_id} |

### Member

| Method | Endpoint |
|---|---|
| GET | /v1/member/requests |
| GET | /v1/member/requests/{request_id} |

### Reviewer

| Method | Endpoint |
|---|---|
| GET | /v1/reviewer/queue |
| POST | /v1/reviewer/requests/{request_id}/claim |
| GET | /v1/reviewer/requests |
| GET | /v1/reviewer/requests/{request_id} |
| POST | /v1/reviewer/requests/{request_id}/decision |

### Operations administrator

| Method | Endpoint |
|---|---|
| GET | /v1/admin/requests |
| GET | /v1/admin/requests/{request_id} |
| GET | /v1/admin/requests/{request_id}/audit |
| POST | /v1/admin/requests/{request_id}/reassign |
| GET | /v1/admin/reviewer-workload |

## Business rules

### Provider submission

- The patient must be linked to the provider's practice.
- Active coverage must exist on the planned service date.
- Service dates are evaluated in the practice timezone.
- Same-day requests are accepted.
- Dates before the current practice-local date are rejected.
- Dates more than one calendar year ahead are rejected.
- Each request contains between 1 and 100 procedures.
- Each procedure contains between 1 and 30 units.
- CPT, HCPCS and ICD-10 formats are validated.
- Clinical notes are optional.
- Validation errors identify corrective actions.

### Reviewer workflow

- Reviewers see available requests in the pending queue.
- Claims are protected using PostgreSQL row locks.
- A request has one assigned reviewer at a time.
- Reviewers cannot review patients they treat.
- Only the assigned reviewer may finalize a decision.
- Every procedure must receive exactly one decision.
- Denied procedures require a nonblank reason.
- Finalization is atomic.
- Final decisions cannot be modified.

### Member visibility

- Members see only their own requests.
- Members see individual procedure decisions.
- Clinical notes and reviewer reasoning are excluded.
- Diagnosis and internal reviewer metadata are excluded.

### Administrative oversight

- Administrators can inspect all authorization requests.
- Administrators can inspect business audit history.
- Administrators can reassign requests in review.
- Reassignment requires a reason.
- Reassignment cannot introduce a treatment conflict.
- Administrators cannot override final clinical decisions.
- Reviewer workload reporting is available.

## Audit and support

Successful business transitions create audit events
inside the same transaction as the corresponding
authorization changes.

Audit records include:

- Request identifier.
- Actor identifier.
- Action.
- Timestamp.
- Relevant transition metadata.

Business audit history and operational request logs
serve different purposes.

Operational logs contain:

- Server-generated request correlation ID.
- HTTP method.
- Route template.
- Response status.
- Execution duration.
- Safe error classification.

Every API response includes X-Request-ID and
Cache-Control: no-store.

Unexpected request failures return a sanitized
error response.

See the [support runbook](docs/support-runbook.md).

## Database security

The application demonstrates defense in depth:

1. Application-level authentication and authorization.
2. Explicit role-specific response schemas.
3. PostgreSQL constraints and transaction locking.
4. Final decision and audit immutability triggers.
5. Tested restricted runtime database permissions.

Separate migration and runtime database roles are
documented for deployment environments.

The local Docker Compose demonstration uses
development database credentials.

See [database security](docs/deployment/database-security.md)
for the restricted role configuration and limitations.

## Local Python development

Start the database:

```bash
docker compose up -d --wait db
```

Create the virtual environment:

```bash
python3.11 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
python -m pip check
```

Apply migrations and seed synthetic data:

```bash
python -m alembic upgrade head
python -m scripts.seed_data
```

If the Docker API is running, stop only that service
before starting a native Python API on port 8015:

```bash
docker compose --profile api stop api
```

Start FastAPI:

```bash
python -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8015 \
  --no-access-log
```

## End-to-end demonstration

With Docker Compose running and synthetic data seeded,
activate the local Python environment and execute:

```bash
python -m scripts.demo_workflow
```

The demonstration verifies:

- Application liveness and database readiness.
- Provider authentication and authorization submission.
- Reviewer claiming and administrative reassignment.
- Mixed procedure-level approval and denial.
- Member and provider visibility.
- Cross-member and cross-practice access restrictions.
- Complete audit history and actor attribution.
- Final decision protection.

Each execution creates a new synthetic authorization.
The resulting record and audit history are preserved
for inspection.

The script prints verification results without exposing
bearer tokens.

## Automated testing

Run the complete isolated regression suite:

```bash
python -m scripts.run_tests -q
```

Run migration downgrade and reapplication verification:

```bash
VERIFY_MIGRATIONS=1 python -m scripts.run_tests -q
```

The runner:

1. Creates a uniquely named PostgreSQL test database.
2. Applies the database migrations.
3. Optionally verifies migration reversibility.
4. Loads synthetic reference data.
5. Executes Pytest.
6. Removes the disposable database.

Direct Pytest execution against the development
database is intentionally blocked.

The runner requires a local PostgreSQL administration
connection capable of creating test databases and roles.

### Test coverage

The suite includes:

- Authentication and authorization.
- Provider submission validation.
- Patient and practice isolation.
- Coverage and timezone boundary cases.
- Concurrent reviewer claims.
- Conflict-of-interest prevention.
- Procedure decision validation.
- Concurrent finalization and reassignment.
- Audit transaction rollback.
- Direct SQL immutability checks.
- Privacy-conscious operational diagnostics.
- Database readiness checks.
- Restricted database permissions.
- Independently authenticated runtime database login.

Latest verified local execution:

178 passed in 3.22 seconds.

This is an observed test result, not a guaranteed
execution time for every environment.

## Code quality

```bash
python -m pip check

python -m ruff check app tests scripts migrations

python -m ruff format --check app tests scripts migrations

python -m alembic check
```

## Continuous integration

GitHub Actions runs the following quality gates:

- Dependency installation and consistency checks.
- Ruff linting and formatting.
- Isolated PostgreSQL regression tests.
- Migration downgrade and reapplication.
- Database schema consistency.
- Docker image build.
- Health and authentication smoke tests.
- Container runtime security assertions.
- Python dependency vulnerability auditing.

The first GitHub Actions workflow passed in
1 minute and 53 seconds at commit e054426.

See the latest workflow status in the repository's
Actions tab.

## Repository organization

```text
app/
    main.py
    database.py
    models.py
    security.py
    provider.py
    member.py
    reviewer.py
    reviewer_decisions.py
    admin.py
    health.py
    observability.py
    role-specific schemas and response helpers

migrations/
    versions/

scripts/
    seed_data.py
    issue_token.py
    run_tests.py

tests/
    unit/
    integration/

deploy/
    postgres/
        runtime_grants.sql
    aws/
        Dockerfile

docs/
    decisions/
    deployment/
    ai-usage.md
    challenge-requirements.md
    support-runbook.md

.github/workflows/
    ci.yml

Dockerfile
compose.yaml
requirements.txt
.env.example
```

## Decisions and assumptions

| Requirement or ambiguity | Implementation decision |
|---|---|
| Nationwide provider offices | Evaluate dates in the practice timezone. |
| Procedures that already happened | Reject earlier dates; accept same-day requests. |
| One-year request limit | Use one calendar year rather than a fixed 365-day interval. |
| More than 30 units is usually a typo | Reject units above 30 with validation feedback. |
| Procedure and diagnosis coding | Validate syntax rather than consult an external medical code catalog. |
| Provider visibility | Treat the practice as the submitting office. |
| Reviewer ownership | Serialize claims and reassignment using database row locks. |
| Mixed procedure outcomes | Derive partially_approved rather than force a binary request outcome. |
| Member privacy | Exclude internal notes, diagnosis and reviewer reasoning. |
| Provider reasoning visibility | Do not expose internal reviewer reasoning in provider responses. |
| Administrative authority | Permit operational reassignment but not clinical overrides. |
| Identity service simulation | Use signed demo tokens and database-resolved roles. |
| Future auditor role | Keep role-specific API boundaries; do not implement an auditor role prematurely. |
| Partner submissions | Use synchronous REST; duplicate submission prevention is not implemented. |
| Reviewer workload | Count requests currently assigned and in review. |
| AWS compatibility | Provide a containerized application and deployment guide without provisioning cloud resources. |
| Notifications | Leave decision notifications as an optional future feature. |

Detailed architecture decisions are recorded in
[Architecture Decision Records](docs/decisions/).

## AWS deployment

The application targets a container-based deployment
using:

- Amazon ECR.
- Amazon ECS Fargate.
- Amazon RDS PostgreSQL.
- Application Load Balancer.
- AWS Secrets Manager.
- Amazon CloudWatch.

The AWS-specific Docker image has been built locally.

No AWS infrastructure has been provisioned.

See the [AWS deployment guide](docs/deployment/aws.md).

## AI-assisted development

AI tools were used throughout development for:

- Requirements analysis and architecture exploration.
- Candidate application code and database migrations.
- Test generation and negative scenario identification.
- Security review and debugging.
- Deployment and documentation assistance.

AI-generated changes were reviewed and iteratively
validated through local execution, PostgreSQL tests,
static analysis and continuous integration.

Examples of observed AI mistakes and corrections:

- Non-idempotent import modification introduced
  duplicate imports. Ruff identified the problem,
  and the imports were corrected.
- Generated tests used a deprecated TestClient
  integration. Tests were changed to HTTPX ASGITransport.
- Generated code introduced lint violations.
  The affected code was corrected and retested.
- Database protection required explicit SQLAlchemy
  flush ordering before parent request finalization.
- Destructive test cleanup was replaced with
  disposable PostgreSQL databases to preserve
  development records.

See [AI usage and engineering history](docs/ai-usage.md)
for the detailed record.

## Limitations and production considerations

This is an engineering challenge implementation,
not a production healthcare service.

- Only synthetic data is supported.
- Identity integration is simulated.
- Application authorization remains responsible for
  patient-level data isolation.
- Privileged database administrators can bypass
  database-level protections.
- The restricted runtime role does not independently
  enforce every business workflow rule.
- Idempotency keys are not implemented.
- Decision notifications are not implemented.
- Medical code validation is syntactic.
- Synthetic coverage uses fixed date ranges.
- Production load and disaster recovery testing
  have not been performed.
- AWS infrastructure and RDS connectivity are unverified.
- Python dependency auditing does not replace
  complete container and infrastructure scanning.
- HIPAA compliance has not been established.

## Stop the local environment

Stop containers while retaining database records:

```bash
docker compose --profile api down
```

Do not use down -v unless intentionally deleting
the entire synthetic database volume.

## Original engineering challenge

The original requirements are preserved in
[Challenge Requirements](docs/challenge-requirements.md).


## Requirements traceability

See [Requirements Traceability](docs/requirements-traceability.md) for implementation and verification coverage.
