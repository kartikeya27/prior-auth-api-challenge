# ADR 005: Atomic Decision Finalization

## Context

Each procedure requires an individual clinical decision.
Reviewers submit all decisions together.

Final decisions cannot be modified.

## Decision

Require the authenticated reviewer to own the request.

Acquire a PostgreSQL row lock before validating
ownership and workflow status.

Require exactly one decision for each procedure
belonging to the authorization.

Reject missing, duplicate and foreign procedure IDs.

Require nonblank denial reasons.

Recheck reviewer conflicts of interest before
finalization.

Persist procedure decisions, request status, decision
timestamp and audit event in one transaction.

Derive the overall outcome from procedure decisions.

Return HTTP 409 when a finalized decision is submitted
again.

Use separate reviewer and member response schemas.

## Concurrency

All request mutations must acquire the same
authorization row lock.

Administrative reassignment must follow this strategy
to prevent races with finalization.

## Alternatives considered

### Independent procedure decision endpoints

Rejected because partial decisions could become
visible before the complete request is finalized.

### Application-level mutexes

Rejected because separate service instances do not
share process-local locks.

## Assumptions

Approval reasoning is optional.

Reviewers may retrieve requests currently assigned
to them, including completed decisions.

Internal reviewer reasoning is excluded from member
and provider responses.

## Limitations

Decision immutability is currently enforced through
the application workflow.

Privileged direct database updates are not prevented.

Database permissions and append-only audit protection
remain separate hardening tasks.

No appeal workflow is included.
