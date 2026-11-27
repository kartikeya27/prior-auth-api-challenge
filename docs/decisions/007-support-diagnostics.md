# ADR 007: Support Diagnostics and Safe Logging

## Context

Support engineers must investigate unsuccessful
provider submissions without exposing sensitive
healthcare information.

## Decision

Generate a server-side UUID for every HTTP request.

Return the identifier using the X-Request-ID header.

Log structured operational events containing:

- Request correlation ID
- HTTP method
- Route template
- HTTP status
- Request duration
- Safe error code

Avoid logging raw URLs, request payloads, JWTs
and raw database exception messages.

Return sanitized internal server errors.

Prevent API response caching.

Maintain business audit events independently
of operational logs.

## Alternatives considered

### Logging complete requests and responses

Rejected because healthcare payloads may contain
sensitive information.

### Trusting caller-provided request IDs

Rejected to avoid arbitrary client-controlled
correlation identifiers.

### Application exception handling

Use a narrow Ruff BLE001 suppression at the
application exception boundary to sanitize
unexpected failures.

## Verification

Eleven observability integration tests passed.

The complete regression suite passed with
151 tests in 2.78 seconds.

## Limitations

Centralized production logging is not configured.

Operational logs are not transactional.

Restricted diagnostic tooling would be needed
for more complex production incidents.

Database-enforced audit integrity and isolated
test infrastructure remain outstanding.
