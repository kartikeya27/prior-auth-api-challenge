# ADR 002: Identity and Access Control

## Status

Accepted for the challenge implementation.

## Context

The API serves members, providers, clinical reviewers
and operations administrators.

An external identity provider is assumed.
The challenge uses simulated identities.

## Decision

Use signed JWT bearer tokens for authentication.

Validate:

- Token signature
- Explicit signing algorithm
- Expiration
- Issuer
- Audience
- Required identity claims

Resolve the authenticated user's role and associations
from PostgreSQL.

Do not trust role claims supplied inside a token.

Use reusable FastAPI dependencies for role enforcement.

Enforce resource-level permissions within business
workflows and queries.

## Alternatives considered

### Custom username and password authentication

Rejected because identity management is outside
the core challenge scope.

### Trusting role claims without database validation

Rejected because token roles could become stale.

## Production evolution

Replace the simulated issuer with an external OIDC
identity provider.

Use asymmetric signatures and key rotation.

Store signing credentials in managed secret storage.

Define token revocation and identity lifecycle policies.

## Limitations

The local token generator is for synthetic development
identities only.

It is not a production authentication service.

Resource-level authorization is implemented alongside
the corresponding business API endpoints.

Startup configuration validation remains a future
hardening task.
