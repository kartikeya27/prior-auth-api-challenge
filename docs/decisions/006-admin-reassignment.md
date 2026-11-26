# ADR 006: Administrative Reassignment

## Context

Operations administrators manage authorization
workflows and reviewer assignments.

Reassignment may occur concurrently with reviewer
decision finalization.

## Decision

Provide separate administrator API endpoints.

Restrict administrative operations to the admin role.

Allow administrators to inspect all requests,
procedure decisions and audit history.

Allow reassignment only for requests currently
assigned and in review.

Acquire the same PostgreSQL authorization row lock
used by claim and finalization operations.

Validate the target reviewer's identity, role and
conflict-of-interest eligibility.

Require a nonblank administrative reason.

Persist the reviewer transfer and audit event
in the same transaction.

Reject reassignment of finalized requests.

Calculate open reviewer workload directly from
in-review authorization assignments.

## Concurrency guarantees

If finalization acquires the lock first,
reassignment is rejected.

If reassignment acquires the lock first,
the previous reviewer loses decision authority.

Both operations cannot successfully mutate the
same request in this scenario.

## Alternatives considered

### Force reassignment without locking

Rejected because reviewer ownership could change
during decision finalization.

### Store workload counters independently

Rejected because counters could become inconsistent
with actual authorization assignments.

## Assumptions

Administrative reassignment requires an existing
reviewer assignment.

Administrators do not directly make clinical
decisions.

Open workload counts include only in-review requests.

Reassignment reasons are internal operational data.

## Limitations

Reference identity and patient relationships are
treated as stable seeded data.

Administrative access auditing and production
database permissions require further hardening.

The API is not certified as HIPAA compliant.

Dedicated test database isolation remains pending.
