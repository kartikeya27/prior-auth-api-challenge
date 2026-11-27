# Partner API Integration Guide

## Introduction

The Prior Authorization API enables provider offices
to submit authorization requests and retrieve
procedure-level decisions.

This document describes the provider integration
contract for external systems.

The current implementation supports synthetic
data only.

## 1. Connection details

Local base URL:

    http://127.0.0.1:8015

API version:

    /v1

Interactive documentation:

    http://127.0.0.1:8015/docs

Machine-readable OpenAPI specification:

    http://127.0.0.1:8015/openapi.json

Production deployments must use HTTPS.

## 2. Authentication

Protected endpoints require a bearer token.

Required HTTP header:

    Authorization: Bearer ACCESS_TOKEN

JSON requests also require:

    Content-Type: application/json

The application validates:

- Token signature.
- Expected issuer.
- Expected audience.
- Expiration.
- Caller identity.

The caller's role and practice association are
resolved from trusted database records.

The simulated identity service issues tokens
valid for 30 minutes.

There is no public login or token issuance endpoint.

### Local demonstration authentication

Generate a synthetic provider token:

```bash
BASE_URL="http://127.0.0.1:8015"

PROVIDER_TOKEN=$(docker compose --profile api exec -T api \
  python -m scripts.issue_token provider-east)
```

Verify the authenticated identity:

```bash
curl -fsS "$BASE_URL/v1/me" \
  -H "Authorization: Bearer $PROVIDER_TOKEN"
```

Example response:

```json
{
  "user_id": "provider-east",
  "role": "provider",
  "member_id": null,
  "practice_id": 1
}
```

Do not log or persist bearer tokens in
application diagnostics.

## 3. Provider endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /v1/provider/requests | Submit authorization |
| GET | /v1/provider/requests | List practice requests |
| GET | /v1/provider/requests/{request_id} | Retrieve request and decisions |

A provider can access authorization requests
associated with its own practice.

The practice association is derived from the
authenticated identity, not from a request field.

## 4. Submit an authorization

Endpoint:

    POST /v1/provider/requests

Success status:

    HTTP 201 Created

### Request fields

| Field | Type | Required | Rules |
|---|---|---|---|
| member_id | Integer | Yes | Positive ID linked to the practice |
| diagnosis_code | String | Yes | Supported ICD-10 syntax |
| service_date | Date | Yes | YYYY-MM-DD |
| clinical_note | String or null | No | Maximum 4000 characters |
| procedures | Array | Yes | Between 1 and 100 procedures |

Each procedure contains:

| Field | Type | Required | Rules |
|---|---|---|---|
| code_system | String | Yes | CPT or HCPCS |
| procedure_code | String | Yes | Supported five-character format |
| units | Integer | Yes | Between 1 and 30 |

Unexpected request fields are rejected.

### Example submission

Generate a demonstration service date seven
days ahead in the East practice timezone:

```bash
SERVICE_DATE=$(python3 -c \
  'from datetime import datetime,timedelta; from zoneinfo import ZoneInfo; print(datetime.now(ZoneInfo("America/New_York")).date()+timedelta(days=7))')
```

The seeded coverage for members 1 and 2 ends
on December 31, 2028.

Choose a service date within the seeded coverage
period when executing this demonstration.

Submit two procedures:

```bash
RESPONSE=$(curl -fsS \
  -X POST "$BASE_URL/v1/provider/requests" \
  -H "Authorization: Bearer $PROVIDER_TOKEN" \
  -H "Content-Type: application/json" \
  --data "{
    \"member_id\": 1,
    \"diagnosis_code\": \"M25.561\",
    \"service_date\": \"$SERVICE_DATE\",
    \"clinical_note\": \"Synthetic clinical note\",
    \"procedures\": [
      {
        \"code_system\": \"CPT\",
        \"procedure_code\": \"97110\",
        \"units\": 6
      },
      {
        \"code_system\": \"HCPCS\",
        \"procedure_code\": \"E0114\",
        \"units\": 1
      }
    ]
  }")

printf '%s\n' "$RESPONSE" | python3 -m json.tool
```

Illustrative successful response:

```json
{
  "id": 101,
  "member_id": 1,
  "practice_id": 1,
  "diagnosis_code": "M25.561",
  "service_date": "2026-12-03",
  "clinical_note": "Synthetic clinical note",
  "status": "pending",
  "outcome": null,
  "procedures": [
    {
      "id": 201,
      "code_system": "CPT",
      "procedure_code": "97110",
      "units": 6,
      "decision": "pending"
    },
    {
      "id": 202,
      "code_system": "HCPCS",
      "procedure_code": "E0114",
      "units": 1,
      "decision": "pending"
    }
  ]
}
```

The IDs and dates above are illustrative.

Persist the actual authorization ID returned
by the API in the partner's system.

### Submission business rules

- The patient must be linked to the practice.
- Coverage must be active on the service date.
- Same-day submissions are permitted.
- Past service dates are rejected.
- Dates more than one calendar year ahead
  are rejected.
- Dates are evaluated in the practice timezone.
- Procedure units must be integers from 1 to 30.
- Medical code validation is syntactic.
- Code existence and medical necessity are not
  independently evaluated by the API.

## 5. Retrieve an authorization

Extract the ID from a successful submission:

```bash
REQUEST_ID=$(printf '%s' "$RESPONSE" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
```

Retrieve the authorization:

```bash
curl -fsS \
  "$BASE_URL/v1/provider/requests/$REQUEST_ID" \
  -H "Authorization: Bearer $PROVIDER_TOKEN"
```

Success status:

    HTTP 200 OK

A missing request or a request belonging to
another practice returns HTTP 404.

This prevents the API from revealing whether
an inaccessible authorization exists.

## 6. List authorizations

```bash
curl -fsS \
  "$BASE_URL/v1/provider/requests?limit=20&offset=0" \
  -H "Authorization: Bearer $PROVIDER_TOKEN"
```

Pagination parameters:

| Parameter | Default | Allowed range |
|---|---|---|
| limit | 50 | 1 through 100 |
| offset | 0 | Nonnegative integer |

The response is a JSON array.

Provider requests are ordered by descending
authorization ID.

An empty array indicates no matching records
for the requested page.

Offset pagination does not provide a stable
snapshot across separate requests when new
authorizations are being created.

## 7. Authorization lifecycle

| Status | Meaning |
|---|---|
| pending | Submitted and awaiting reviewer assignment |
| in_review | Assigned to a reviewer |
| decided | All procedure decisions finalized |

Lifecycle:

    pending -> in_review -> decided

An operations administrator may reassign
an authorization while it is in review.

A finalized authorization cannot be modified
through the API.

### Procedure decision values

- pending
- approved
- denied

### Authorization outcome values

| Outcome | Meaning |
|---|---|
| null | Request is not yet finalized |
| approved | All procedures approved |
| denied | All procedures denied |
| partially_approved | Mixed approval and denial |

A provider should inspect each procedure's
decision, not assume the entire request has
a single binary outcome.

Illustrative finalized response fragment:

```json
{
  "status": "decided",
  "outcome": "partially_approved",
  "procedures": [
    {
      "id": 201,
      "code_system": "CPT",
      "procedure_code": "97110",
      "units": 6,
      "decision": "approved"
    },
    {
      "id": 202,
      "code_system": "HCPCS",
      "procedure_code": "E0114",
      "units": 1,
      "decision": "denied"
    }
  ]
}
```

Internal reviewer reasoning is not included
in provider responses.

The implementation does not support appeals
or retroactive authorization requests.

## 8. Error handling

Clients must evaluate the HTTP status before
processing the response body.

| HTTP status | Meaning | Recommended client behavior |
|---|---|---|---|
| 200 | Successful retrieval | Process response |
| 201 | Authorization created | Persist returned ID |
| 401 | Missing or invalid credentials | Obtain valid credentials |
| 403 | Insufficient permissions | Verify caller authorization |
| 404 | Missing or inaccessible resource | Verify request ID and practice |
| 422 | Invalid submission | Correct the request before retrying |
| 500 | Unexpected server failure | Record correlation ID and investigate |
| 503 | Service not ready | Back off and retry safe reads |

HTTP 409 is also used by internal reviewer
and administrative workflow endpoints for
state conflicts.

### Business validation error

Example:

```json
{
  "detail": {
    "code": "COVERAGE_INACTIVE",
    "message": "Patient must have active coverage on the planned service date.",
    "field": "service_date"
  }
}
```

Provider submission error codes:

| Error code | Correction |
|---|---|
| PATIENT_NOT_LINKED | Select a patient linked to the practice |
| SERVICE_DATE_IN_PAST | Correct the service date |
| SERVICE_DATE_TOO_FAR | Select a date within one calendar year |
| COVERAGE_INACTIVE | Verify coverage on the service date |

### Request schema validation error

Malformed fields return HTTP 422.

The detail property contains a list of
validation errors.

Each entry contains:

- loc: Location of the invalid field.
- msg: Human-readable validation message.
- type: Validation error classification.

Raw submitted values are not included in
the validation response.

Business validation errors and schema validation
errors have different detail structures.

Clients must support both.

### Unexpected server error

Example:

```json
{
  "detail": {
    "code": "INTERNAL_ERROR",
    "message": "An unexpected error occurred. Contact support with the request ID.",
    "request_id": "example-correlation-id"
  }
}
```

The API intentionally excludes raw database
exceptions and internal stack traces.

## 9. Correlation and support

Every application response includes:

    X-Request-ID: SERVER_GENERATED_UUID
    Cache-Control: no-store

When reporting a failed operation, provide:

- X-Request-ID.
- Approximate UTC timestamp.
- HTTP method.
- Endpoint.
- HTTP status.
- Safe business error code, when available.

Do not send bearer tokens, database credentials
or unnecessary clinical information to support.

The support team can correlate this identifier
with structured operational logs.

See support-runbook.md for internal troubleshooting.

## 10. Retries and duplicate submissions

GET operations are safe to retry.

Use exponential backoff with jitter for transient
network failures and service unavailability.

Do not retry validation failures without
correcting the submitted data.

POST submission requests are not idempotent.

The API does not currently support idempotency keys.

If a submission times out, the authorization
may already have been created.

Do not blindly repeat a timed-out POST.

Reconcile the result using known request IDs,
the practice's recent requests and support
correlation information when available.

If the result cannot be established reliably,
contact support before resubmitting.

## 11. Decision retrieval and notifications

The current implementation uses synchronous REST.

Provider systems can periodically retrieve
authorization status using the detail endpoint.

Stop polling once the authorization reaches
the decided state.

There are no implemented decision webhooks,
email notifications or event subscriptions.

Polling intervals should be coordinated with
the service operator.

## 12. Synthetic integration test scenarios

| Scenario | Expected result |
|---|---|
| East provider submits for member 1 | HTTP 201 |
| East provider submits for member 2 | HTTP 422: PATIENT_NOT_LINKED |
| East provider submits for member 3 | HTTP 422: COVERAGE_INACTIVE |
| Procedure units exceed 30 | HTTP 422 |
| Missing bearer token | HTTP 401 |
| Member token calls provider endpoint | HTTP 403 |
| Provider retrieves another practice's request | HTTP 404 |
| Provider retrieves finalized request | HTTP 200 with procedure decisions |

These examples require service dates within
the applicable synthetic coverage period.

## 13. Health endpoints

    GET /health/live
    GET /health/ready

Liveness verifies the API process is responding.

Readiness verifies database connectivity and
the expected migration revision.

These endpoints do not require bearer tokens.

A successful readiness response is:

```json
{
  "status": "ready"
}
```

An unready response returns HTTP 503.

## 14. Security and data handling

- Use HTTPS outside local development.
- Protect bearer tokens and credentials.
- Avoid unnecessary clinical data in logs.
- Respect the no-store cache directive.
- Do not expose internal application identities.
- Do not use real patient information.
- Apply access controls in the partner system.

This challenge implementation is not
represented as HIPAA-compliant.

## 15. Related documentation

- ../README.md
- challenge-requirements.md
- support-runbook.md
- deployment/database-security.md
- deployment/aws.md

When finished with the local demonstration:

```bash
unset PROVIDER_TOKEN RESPONSE REQUEST_ID SERVICE_DATE
```
