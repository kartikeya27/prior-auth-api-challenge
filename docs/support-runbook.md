# Prior Authorization API - Support Runbook

## Investigating unsuccessful submissions

Ask the provider for the X-Request-ID response header.

Search operational logs using the correlation ID:

    grep -F "REQUEST_ID" ~/prior-auth-local-logs/api.log

Inspect the HTTP status, route, error code and
request duration.

Do not request authentication tokens or clinical
notes through support messages.

## Common error codes

| Error code | Recommended action |
|---|---|
| PATIENT_NOT_LINKED | Verify patient-practice relationship |
| COVERAGE_INACTIVE | Verify coverage on the service date |
| SERVICE_DATE_IN_PAST | Correct the service date |
| SERVICE_DATE_TOO_FAR | Select an eligible service date |
| VALIDATION_ERROR | Correct identified input fields |
| AUTHENTICATION_REQUIRED | Obtain a valid identity token |
| ACCESS_DENIED | Verify user permissions |
| REQUEST_NOT_AVAILABLE | Refresh the reviewer queue |
| DECISION_ALREADY_FINAL | Inspect existing final decisions |
| INTERNAL_ERROR | Escalate using the request ID |

## Unexpected server failures

HTTP 500 responses contain a generic error and
a correlation ID.

Operational logs include the exception category
without exposing the raw exception message.

Escalate repeated failures to engineering.

## Business audit investigation

Operations administrators can retrieve an
authorization lifecycle using:

    GET /v1/admin/requests/{request_id}/audit

Business audit events and operational logs serve
different purposes.

## Privacy precautions

- Never log JWT tokens or raw request bodies.
- Exclude clinical notes from operational logs.
- Exclude internal clinical decision reasoning.
- Restrict access to operational log storage.
- Do not commit operational logs to GitHub.

## Production considerations

Configure centralized logging, access controls,
retention policies and operational alerting before
production deployment.

This application uses synthetic data only.
It is not represented as HIPAA-compliant.
