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
