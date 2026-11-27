# Requirements Traceability

The original engineering challenge is preserved in
challenge-requirements.md.

## Core requirements

| Requirement | Implementation | Verification |
|---|---|---|
| Python and PostgreSQL | FastAPI, SQLAlchemy, PostgreSQL | Regression and CI |
| Simulated identity | app/security.py | Authentication tests |
| Synthetic reference data | scripts/seed_data.py | Seed and integration tests |
| Role-specific APIs | Provider, member, reviewer and admin modules | RBAC tests |
| Patient-practice association | app/provider.py | Submission validation tests |
| Procedure and diagnosis formats | app/authorization_schemas.py | Schema validation tests |
| Service date rules | app/date_rules.py | Date boundary tests |
| Active insurance coverage | app/provider.py | Coverage validation tests |
| Procedure unit limits | API schemas and database constraints | Validation tests |
| Actionable errors | Provider validation and exception handlers | Negative API tests |
| Reviewer queue | app/reviewer.py | Reviewer queue tests |
| Exclusive reviewer ownership | Transactional row locking | Concurrent claim tests |
| Reviewer treatment conflicts | Reviewer and administrator modules | Conflict tests |
| Procedure-level decisions | app/reviewer_decisions.py | Decision tests |
| Required denial reason | Decision schema and database constraints | Negative decision tests |
| Final decision immutability | API and PostgreSQL triggers | Direct SQL and API tests |
| Member privacy | Role-specific response schemas | Privacy and isolation tests |
| Provider visibility | Practice-scoped queries | Cross-practice tests |
| Admin oversight | app/admin.py | Administrative workflow tests |
| Audit history | Transactional AuditEvent records | Audit and rollback tests |
| Support diagnostics | app/observability.py | Observability tests |
| Partner documentation | docs/partner-api-guide.md | OpenAPI and integration guide |
| AWS compatibility | Docker and deployment documentation | Local image build |
| AI usage | docs/ai-usage.md | Recorded issues and corrections |

## Optional requirements

| Requirement | Status |
|---|---|
| Reviewer workload reporting | Implemented |
| Decision notifications | Deferred |

## Demonstration

The end-to-end demonstration exercises:

- Provider submission.
- Reviewer claiming.
- Administrative reassignment.
- Mixed procedure decisions.
- Member and provider visibility.
- Resource access restrictions.
- Audit attribution.
- Final decision protection.

Run:

    python -m scripts.demo_workflow

The verified local demonstration produced authorization
1627 with a partially approved outcome and four
business audit events.

## Verification results

- 178 automated regression tests passed.
- Latest observed regression duration: 2.77 seconds.
- Migration downgrade and reapplication passed.
- 20 end-to-end demonstration checks passed.
- GitHub Actions success reported.
- Local Docker and AWS-specific image builds succeeded.

## Scope boundaries

Provider visibility is defined at the practice level.

Medical code validation is syntactic, not clinical.

Decision notifications, appeals and retroactive
review are not implemented.

Patient-level authorization is enforced by the API,
not PostgreSQL row-level security.

AWS infrastructure and live RDS connectivity have
not been verified.

This implementation uses synthetic data only and
does not establish HIPAA compliance.
