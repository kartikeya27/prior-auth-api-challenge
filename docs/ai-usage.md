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
