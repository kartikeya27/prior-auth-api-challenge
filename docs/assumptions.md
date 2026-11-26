# Phase 2A - Reference data decisions

## Identity

Identity is provided by an external service.
This challenge will simulate that identity service.

A member account represents one patient.
A provider account belongs to one practice.
Multiple provider accounts can belong to the same practice.

Reviewer and admin accounts do not require a practice
association.

## Coverage

Coverage dates are inclusive.

Multiple coverage periods are supported for a member.

A member is considered covered on a service date if
at least one coverage period contains that date.

Open-ended coverage is not supported in this initial
implementation.

## Timezones

Provider practices store IANA timezone identifiers.

The planned service date will be interpreted relative
to the submitting practice's local date.

## Conflicts of interest

Reviewer-patient treatment relationships are maintained
independently of provider-practice relationships.

The reviewer role must be validated by application logic
when using these relationships.

## Data integrity

Database constraints enforce fundamental relational
and date integrity.

Context-dependent business rules belong in application
services.

## Synthetic data

All reference records are fictional.

No actual patient records or clinical information
are used.

## Phase 2B - Authorization domain

### Procedure units

Procedure units must be between 1 and 30 inclusive.

The business description indicates that values above
30 are usually a typo. This implementation interprets
that statement as a hard validation limit.

### Workflow

Requests progress through pending, in_review and
decided states.

A decided request must have an assigned reviewer
and decision timestamp.

### Clinical outcome

The overall outcome is derived from individual
procedure decisions.

Mixed approved and denied procedures produce a
partially approved outcome.

### Reviewer accountability

Denials require a nonblank reason.

Finalization must update procedure decisions,
request state and audit history atomically.

### Audit history

Audit events record the actor, request, action,
timestamp and relevant transition metadata.

Clinical notes must not be copied into general
application logs.

Database-level append-only protection remains
a subsequent implementation task.
