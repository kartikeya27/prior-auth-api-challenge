# AI-Assisted Development

## Scope of assistance

ChatGPT was used throughout development to explore architecture and
business rules, draft application code and PostgreSQL migrations,
generate tests, troubleshoot failures, and prepare deployment and
integration documentation.

Suggestions were incorporated incrementally and validated using
the running application, automated tests, static analysis, and CI.
The service does not use AI to make authorization decisions.

## Engineering decisions

- A modular monolith separates role-specific API contracts while
  retaining straightforward PostgreSQL transaction boundaries.
- Reviewer claiming, reassignment, finalization, and associated
  audit writes use consistent locking and atomic transactions.
- Explicit response schemas protect internal clinical information.
- Database constraints, triggers, and restricted runtime grants
  provide defense in depth.

See the [architecture decision records](decisions/) and
[README](../README.md) for rationale and business assumptions.

## Observed issues and corrections

| Issue | Correction |
|---|---|
| A generated import-update script introduced duplicate SQLAlchemy imports when rerun. | Removed duplicates, checked imports with Ruff, and favored idempotent changes. |
| Generated tests used a deprecated TestClient integration. | Replaced it with HTTPX ASGITransport and reran the tests without reported deprecation warnings. |
| Generated code and migrations contained lint violations. | Corrected imports, annotations, and context-manager style; reran lint and regression checks. |
| Finalized-record protection required explicit ORM write ordering. | Flushed procedure decisions before finalizing the parent request; verified regression and direct SQL integrity tests. |
| The earlier test cleanup relied on deleting committed test records. | Introduced disposable PostgreSQL databases and a test safety guard to preserve development data. |

## Verification

- 178 automated tests passed, including concurrency, access control,
  database integrity, and restricted runtime permission tests.
- 20 end-to-end workflow checks passed against the Dockerized API.
- Migration downgrade and reapplication succeeded.
- Ruff checks and independent GitHub Actions executions passed.

These results verify the tested behavior; they do not replace
engineering review or establish production security or compliance.

## Scope boundaries

Only synthetic data is supported. The identity provider is simulated.
AWS deployment guidance is provided, but live AWS infrastructure and
RDS connectivity have not been verified. HIPAA compliance is not claimed.
