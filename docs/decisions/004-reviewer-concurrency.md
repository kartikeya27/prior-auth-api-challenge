# ADR 004: Reviewer Concurrency

## Context

Multiple reviewers may attempt to claim the same
authorization request concurrently.

Only one reviewer may own a request at any time.

Reviewers must not review patients they treat.

## Decision

Use PostgreSQL row-level locking with
SELECT FOR UPDATE.

Acquire the request lock before validating its
current workflow status.

Validate reviewer conflicts of interest both in
queue filtering and during claim operations.

Persist reviewer assignment, workflow transition
and audit history in one transaction.

Return HTTP 409 when a request is unavailable
for claiming.

Return HTTP 403 for reviewer conflicts of interest.

## Alternatives considered

### Python thread locks

Rejected because application instances running
in separate processes or AWS containers would
not share the same lock.

### Optimistic concurrency control

A conditional update or version column could
also solve the claim race.

Pessimistic row locking was selected for clarity
and reuse in subsequent decision and reassignment
transactions.

## Testing

Use independent PostgreSQL connections to test
concurrent claims.

Verify exactly one successful claim and one
persisted claim audit event.

Inject an audit persistence failure to verify
transaction rollback.

## Limitations

Reference relationships are treated as seeded data.

Concurrent changes to reviewer-patient relationships
are outside the current challenge implementation.

Concurrency tests currently use the synthetic local
database with scoped cleanup.

Dedicated test database isolation remains pending.
