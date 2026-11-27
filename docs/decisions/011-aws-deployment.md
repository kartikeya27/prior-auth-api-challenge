# ADR 011: AWS Deployment Readiness

## Context

The engineering challenge requires a Python and
PostgreSQL service that can run on AWS.

A live cloud deployment is not required.

## Decision

Use a containerized modular monolith deployed
through Amazon ECS Fargate.

Use Amazon RDS PostgreSQL for persistent storage.

Separate application runtime and migration database
credentials.

Use explicit table and column-level privileges.

Retain database triggers as defense in depth.

Use HTTPS ingress, verified database TLS,
managed secrets and centralized operational logs.

Provide an AWS-specific container build with
the RDS certificate trust bundle.

## Alternatives considered

### Kubernetes and Amazon EKS

Not selected because the application does not
currently require Kubernetes orchestration.

### Multiple microservices

Not selected because the current business workflows
benefit from straightforward transactional boundaries.

### Lambda-only architecture

Not selected because the existing containerized
service provides a simpler deployment model.

## Verification

- 11 restricted-role database tests passed.
- Independent runtime authentication test passed.
- 178 complete regression tests passed in 2.91s.
- Migration downgrade and reapplication succeeded.
- No deprecation warnings reported.

## Limitations

No AWS infrastructure has been provisioned.

Cloud networking, RDS TLS connectivity, production
identity, load capacity and recovery procedures
remain unverified.

Only synthetic data is supported.

The design does not establish HIPAA compliance.
