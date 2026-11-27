# ADR 008: Database Integrity and Test Isolation

## Context

Finalized authorization decisions must remain immutable.

Business audit history must preserve historical
accountability.

Automated integration tests must not modify
persistent development records.

## Decision

Create a uniquely named temporary PostgreSQL
database for each test-suite execution.

Apply Alembic migrations and seed synthetic
reference data before executing tests.

Remove the temporary database after testing.

Reject unsafe direct Pytest execution against
the development database.

Implement PostgreSQL triggers to:

- Prevent audit event updates and deletions.
- Prevent modification of finalized authorizations.
- Prevent deletion of finalized authorizations.
- Protect finalized procedure decisions.
- Reject new procedures on finalized requests.
- Prevent procedures from changing parent requests.
- Reject truncation of protected business tables.

Flush procedure decisions before finalizing
the parent authorization.

Keep workflow updates and audit insertion
inside a single database transaction.

## Alternatives considered

### Application-only protection

Rejected as the sole protection because ordinary
direct SQL operations could bypass API validation.

### SQLite for integration testing

Rejected because SQLite does not reproduce
PostgreSQL transaction, locking and trigger behavior.

### Reusing the development database

Rejected because automated tests must not modify
persistent demonstration records.

## Verification

- 151 existing tests passed in an isolated database.
- 12 direct SQL database integrity tests passed.
- 163 complete regression tests passed.
- Migration downgrade and reapplication succeeded.
- Regression tests passed after migration reapplication
  in 2.85 seconds.
- Temporary database cleanup succeeded.
- Ruff linting passed.

## Testing commands

Run the complete isolated regression suite:

    python -m scripts.run_tests -q

Verify migration reversibility and run regression tests:

    VERIFY_MIGRATIONS=1 python -m scripts.run_tests -q

## Limitations

Database owners and privileged administrators can
disable or remove database triggers.

Production runtime database users require
restricted permissions.

The triggers provide defense in depth rather
than complete tamper-proof storage.

Direct SQL clients should follow consistent
authorization row-locking order.

The database triggers do not enforce every
application-level business rule.

Committed integration test records remain in the
temporary database until suite-level cleanup.

Migration verification uses a disposable database
rather than production backup and recovery testing.

This project uses synthetic data only and is
not represented as HIPAA-compliant.
