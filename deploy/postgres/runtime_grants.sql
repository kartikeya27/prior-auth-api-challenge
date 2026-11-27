-- Run as the migration owner after applying migrations.
-- The prior_auth_runtime group role must already exist.
-- Intended for a dedicated application database.

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public
TO prior_auth_runtime;

GRANT SELECT ON TABLE
    public.members,
    public.practices,
    public.users,
    public.coverages,
    public.practice_members,
    public.reviewer_patients,
    public.authorization_requests,
    public.authorization_procedures,
    public.audit_events,
    public.alembic_version
TO prior_auth_runtime;

GRANT INSERT ON TABLE
    public.authorization_requests,
    public.authorization_procedures,
    public.audit_events
TO prior_auth_runtime;

GRANT UPDATE (
    status,
    reviewer_id,
    decided_at
)
ON TABLE public.authorization_requests
TO prior_auth_runtime;

GRANT UPDATE (
    decision,
    decision_reason
)
ON TABLE public.authorization_procedures
TO prior_auth_runtime;

GRANT USAGE ON SEQUENCE
    public.authorization_requests_id_seq,
    public.authorization_procedures_id_seq,
    public.audit_events_id_seq
TO prior_auth_runtime;
