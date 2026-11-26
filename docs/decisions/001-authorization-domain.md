# ADR 001: Authorization Domain Model

## Status

Accepted for the challenge implementation.

## Context

A prior authorization request may contain multiple
procedures, each requiring an individual decision.

The system must maintain reviewer accountability,
transactional consistency and historical traceability.

## Decision

Separate the domain into three relational entities:

- Authorization requests
- Authorization procedures
- Audit events

Separate workflow status from clinical outcome.

Workflow states:

- pending
- in_review
- decided

Derive the overall clinical outcome from individual
procedure decisions.

Use PostgreSQL constraints to enforce basic data
integrity and application services to enforce
cross-table business rules.

Persist business changes and corresponding audit
events within the same database transaction.

## Alternatives considered

### Single JSON document

Rejected because individual procedure validation,
relational integrity and querying would be harder
to maintain.

### Persist the overall outcome separately

Rejected because redundant state could become
inconsistent with individual procedure decisions.

### Microservices

Deferred because a modular monolith provides
sufficient separation without unnecessary
deployment and operational complexity.

## Consequences

- Simpler deployment and maintenance.
- Strong relational integrity.
- Independently evolving API modules.
- Transactional consistency across related records.

## Remaining implementation

- Concurrent reviewer claim protection.
- Final decision immutability.
- Resource-level authorization.
- Append-only audit enforcement.
- Transactional application services.
