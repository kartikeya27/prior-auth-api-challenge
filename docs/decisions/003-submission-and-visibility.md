# ADR 003: Submission and Resource Visibility

## Context

Providers submit prior authorization requests for
patients linked to their practice.

Members and providers have different information
requirements and privacy restrictions.

## Decision

Implement independent provider and member API modules.

Validate request payloads before applying business rules.

Verify patient-practice relationships and insurance
coverage before inserting authorization records.

Determine the current date using the provider
practice's IANA timezone.

Persist the authorization request, procedures and
audit event in one PostgreSQL transaction.

Use explicit response schemas to prevent unauthorized
disclosure of clinical notes and reviewer reasoning.

Scope database queries to authenticated identities.

Load requests and procedures using a single SQL
statement, with pagination applied to requests first.

Return HTTP 404 for inaccessible individual resources.

Exclude submitted input values from validation errors.

## Assumptions

- Same-day procedures are allowed.
- The maximum service date is one calendar year ahead.
- February 29 maps to February 28 where necessary.
- Procedure units are restricted to 1 through 30.
- Medical codes are validated by format only.
- Provider visibility is practice-wide.
- A request may contain up to 100 procedures.
- Clinical notes are limited to 4000 characters.
- List endpoints support offset-based pagination.

## Alternatives considered

### Return ORM objects directly

Rejected because internal fields could be exposed
accidentally.

### Load procedures individually

Rejected because it introduces an N+1 query pattern.

### Persist the request and audit event independently

Rejected because partial failures could leave
authorization records without audit history.

## Limitations

- Duplicate submission prevention is not implemented.
- Authoritative medical code catalogs are not integrated.
- Reviewer workflows are not implemented yet.
- Request correlation logging remains pending.
- Tests use synthetic development reference records.
- Database-level audit immutability remains pending.
