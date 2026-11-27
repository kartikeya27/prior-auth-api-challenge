# AI-Assisted Engineering

## Development approach

AI is used as an engineering assistant for:
- Requirements analysis
- Architecture exploration
- Implementation suggestions
- Test scenario identification
- Code review

Engineering decisions are reviewed against
business requirements and verified through tests.

## Session 001 - Project foundation

AI assistance:
- Proposed a modular monolith.
- Suggested FastAPI and PostgreSQL.
- Provided initial API scaffolding and a health test.

Decisions to validate:
- Business module boundaries.
- Dependency management strategy.
- Database transaction boundaries.

Verification:
- Record actual test results after local execution.

AI mistakes and corrections:
- Record observed mistakes as development progresses.

## Session 002 - PostgreSQL reference data

AI assistance:
- Proposed relational reference data models.
- Suggested PostgreSQL constraints and Alembic migrations.
- Generated candidate seed data and integration tests.
- Suggested replacing the deprecated TestClient usage
  with HTTPX ASGI transport.

Engineering decisions requiring review:
- Identity-to-practice associations.
- Inclusive coverage dates.
- Practice-local timezone interpretation.
- Reviewer treatment relationships.

Verification:
- Record actual migration and test results.
- Inspect generated migration before applying it.
- Review database constraints and transaction behavior.

Observed issue:
- The initial TestClient implementation produced a
  Starlette deprecation warning.

Proposed correction:
- Use HTTPX ASGI transport directly and verify the
  resulting test output.

## Observed issue - Duplicate imports

The AI-generated import-update script was not idempotent.
Repeated execution introduced duplicate SQLAlchemy imports.

Detection:
- Ruff reported I001 and F811 violations.

Correction:
- Removed duplicate imports using Ruff autofix.
- Verified that all nine database models loaded.

Engineering lesson:
- Prefer idempotent development scripts.
- Run static analysis after automated code modifications.
- Verify generated changes before committing.

## Phase 2B - Engineering verification

AI assistance:

- Proposed authorization domain models.
- Suggested database integrity constraints.
- Generated candidate integration tests.
- Drafted architecture decision documentation.

Observed issue:

The generated integration test used timezone.utc
instead of the Python 3.11 UTC alias.

Detection:

Ruff reported UP017.

Correction:

Applied Ruff autofix and verified code formatting.

Additional verification:

- PostgreSQL migration applied successfully.
- Alembic reported no schema drift.
- Ruff linting and formatting checks passed.

Remaining work:

- Concurrent reviewer ownership.
- Final decision immutability.
- API authorization.
- Append-only audit protection.
- Isolated test database fixtures.

Regression verification: 25 tests passed.

## Phase 3 - Identity and access control

AI assistance:

- Suggested JWT authentication architecture.
- Proposed reusable role authorization dependencies.
- Generated candidate security implementation.
- Identified negative authentication test scenarios.
- Drafted the identity architecture decision record.

Engineering decisions:

- Keep token issuance local and development-only.
- Resolve trusted roles from PostgreSQL.
- Restrict the accepted signing algorithm.
- Validate issuer, audience and expiration.
- Separate authentication from resource authorization.

Verification:

Record actual authentication results, security test
results and independently reviewed corrections.

Production limitations:

- Simulated identity provider.
- Shared-secret signing for local demonstration.
- No production token revocation service.
- Resource-level checks implemented with business APIs.

Phase 3 regression verification: 44 tests passed.

## Phase 4 - Submission and resource visibility

AI assistance:

- Proposed input validation schemas.
- Drafted provider and member API implementations.
- Suggested timezone-aware date validation.
- Proposed transactional submission with audit events.
- Suggested explicit response schemas.
- Generated candidate integration and unit tests.
- Explored alternatives to N+1 queries.

Design improvements:

- Independent member and provider response schemas.
- Single-statement loading of requests and procedures.
- Validation errors omit raw submitted input values.
- API-level timezone boundary testing.
- Fault injection for audit insertion failures.

Engineering review:

- Verify business requirements against the challenge.
- Review database query ownership restrictions.
- Review transaction boundaries.
- Inspect member responses for internal fields.
- Review test isolation and actual test results.

Remaining work:

- Reviewer concurrency protection.
- Clinical decision finalization.
- Administrative reassignment.
- Append-only audit protection.
- Production-oriented error logging and observability.
- Dedicated test database isolation.

Phase 4 regression verification: 71 tests passed.

## Phase 5A - Reviewer queue and concurrent claims

AI assistance:
- Proposed PostgreSQL row-level locking.
- Drafted reviewer queue and claim endpoints.
- Generated candidate concurrency and security tests.
- Suggested audit failure injection tests.

Engineering decisions:
- Use database locks instead of Python mutexes.
- Validate workflow state after acquiring the lock.
- Enforce reviewer conflict checks at claim time.
- Persist reviewer assignment and audit atomically.

Verified results:
- 86 automated tests passed in 0.97 seconds.
- Ruff linting and formatting checks passed.
- Alembic reported no schema drift.
- Concurrent claim regression test passed.
- Audit failure rollback test passed.

Remaining limitations:
- Final decision workflow is not implemented yet.
- Administrative reassignment remains pending.
- Dedicated test database isolation remains pending.

## Phase 5B - Atomic decision finalization

AI assistance:

- Proposed decision input and response schemas.
- Drafted reviewer detail and finalization endpoints.
- Suggested exact procedure-set validation.
- Proposed concurrency and fault-injection tests.

Engineering decisions:

- Finalize all procedure decisions together.
- Reuse PostgreSQL authorization row locking.
- Validate ownership after acquiring the lock.
- Reject modifications to finalized decisions.
- Persist decisions and audit records atomically.
- Keep internal reasoning out of member responses.

Verification:

Record actual regression results, concurrent
finalization results and manual API demonstration.

Limitations:

- Database-level final decision protection is pending.
- Administrative reassignment is pending.
- Dedicated test database isolation is pending.

Phase 5B regression verification: 105 tests passed.

## Phase 5C - Administrative oversight

AI assistance:

- Proposed administrator API endpoints.
- Suggested safe reviewer reassignment rules.
- Generated candidate role and visibility tests.
- Proposed concurrent reassignment and
  decision-finalization tests.
- Suggested SQL aggregation for reviewer workload.

Engineering decisions:

- Use a shared authorization row-locking strategy.
- Require an administrative reassignment reason.
- Reject reassignment of finalized requests.
- Validate target reviewer eligibility.
- Derive workload counts from current assignments.
- Keep clinical decision authority separate
  from administrative authority.

Verification:

Record actual regression results, concurrency
test results and manual reassignment evidence.

Remaining limitations:

- Direct database immutability protection.
- Request correlation and support diagnostics.
- Dedicated test database isolation.
- Production identity provider integration.
- Cloud deployment and operational hardening.

Phase 5C regression verification: 140 tests passed.

## Phase 6A - Support diagnostics and observability

AI assistance:

- Proposed request correlation middleware.
- Drafted structured logging and safe error handling.
- Generated candidate diagnostic and privacy tests.
- Suggested a narrow BLE001 lint suppression.
- Drafted operational support documentation.

Engineering decisions:

- Generate correlation identifiers server-side.
- Separate operational logs from business audits.
- Exclude sensitive clinical payloads and tokens.
- Log route templates instead of raw resource URLs.
- Return generic unexpected error responses.

Verified automated results:

- 11 observability tests passed in 0.42 seconds.
- 151 regression tests passed in 2.78 seconds.

Remaining limitations:

- Centralized production logging.
- Production monitoring and retention policies.
- Database-enforced audit integrity.
- Dedicated test database isolation.

## Phase 6B - Database integrity and isolated testing

AI assistance:

- Proposed disposable PostgreSQL test databases.
- Drafted database safety guards.
- Suggested PostgreSQL immutability triggers.
- Identified SQLAlchemy flush-order requirements.
- Generated candidate direct SQL integrity tests.
- Proposed migration downgrade and upgrade testing.

Engineering decisions:

- Preserve persistent development records.
- Isolate automated integration testing.
- Protect audit history from ordinary SQL mutations.
- Protect finalized authorizations and procedures.
- Persist procedure decisions before finalization.
- Preserve atomic transaction behavior.

Verified results:

- Initial isolated regression: 151 tests passed.
- Database integrity tests: 12 passed in 0.19 seconds.
- Complete regression: 163 tests passed in 2.52 seconds.
- Migration downgrade and reapplication succeeded.
- Post-migration regression: 163 passed in 2.85 seconds.
- Temporary database cleanup succeeded.
- Ruff linting passed.

Remaining limitations:

- Least-privilege production database roles.
- Privileged administrator tampering.
- Production backup and recovery verification.
- Deterministic isolation between committed test cases.
- Production monitoring and deployment.

## Phase 7A - Containerized application deployment

AI assistance:

- Proposed Dockerfile and Docker Compose configuration.
- Suggested non-root container execution.
- Drafted readiness endpoint and integration tests.
- Suggested filesystem and capability restrictions.
- Assisted with diagnosing a local port conflict.
- Drafted container deployment documentation.

Engineering decisions:

- Preserve the existing PostgreSQL database volume.
- Use an optional Docker Compose API profile.
- Separate database migrations from API startup.
- Inject credentials at runtime.
- Exclude local secrets from Docker image builds.
- Separate liveness and readiness probes.
- Retain native Python development support.

Issue encountered:

The Docker API container initially failed to start
because an existing native Python process occupied
port 8015.

The existing process was stopped and the Docker
deployment subsequently became healthy.

Verified results:

- FastAPI and PostgreSQL containers healthy.
- Liveness and readiness endpoints successful.
- 166 automated tests passed in 2.76 seconds.
- Migration downgrade and reapplication successful.
- Ruff linting and formatting passed.
- No database schema drift detected.

Remaining limitations:

- Production database permissions.
- Production identity provider integration.
- Runtime dependency separation.
- AWS infrastructure configuration.
- Automated GitHub Actions verification.

## Phase 7B - Continuous integration

AI assistance:

- Drafted GitHub Actions workflow configuration.
- Recommended isolated PostgreSQL execution.
- Proposed temporary credential generation.
- Drafted container authentication smoke tests.
- Suggested container runtime security assertions.
- Recommended Python dependency vulnerability auditing.

Engineering decisions:

- Reuse the existing integration test runner.
- Run migration verification automatically.
- Use blocking quality gates.
- Restrict repository permissions.
- Avoid persistent CI credentials.
- Clean up disposable CI resources.
- Separate continuous integration from deployment.

Verified results:

- First GitHub Actions workflow succeeded.
- Commit: e054426.
- Workflow duration: 1 minute and 53 seconds.
- Independent GitHub-hosted execution successful.
- Previous local regression: 166 passing tests.

Remaining limitations:

- Immutable GitHub Actions version pinning.
- Container operating-system vulnerability scanning.
- Production database permission separation.
- AWS infrastructure deployment verification.

## Phase 7C - AWS deployment readiness

AI assistance:

- Reviewed application database access requirements.
- Proposed column-level PostgreSQL permissions.
- Drafted restricted-role workflow tests.
- Drafted independent database login verification.
- Identified the TestClient deprecation warning.
- Suggested replacing TestClient with ASGITransport.
- Identified a remaining SIM117 lint violation.
- Drafted AWS deployment and security documentation.
- Proposed an AWS-specific certificate bundle image.

Engineering decisions:

- Separate runtime and migration credentials.
- Prevent application access to schema ownership.
- Preserve existing authorization workflows.
- Test permissions using disposable databases.
- Retain the existing local development environment.
- Avoid provisioning unnecessary paid AWS resources.

Verified results:

- 11 restricted database permission tests passed.
- Independent database login test passed.
- 178 automated tests passed in 2.91 seconds.
- Migration round-trip verification passed.
- No deprecation warnings reported.

Limitations:

- Local Docker uses development credentials.
- AWS infrastructure is not provisioned.
- Production identity integration remains outstanding.
- RDS connectivity and production TLS are unverified.
- Full production security and compliance are outside
  the verified scope.
