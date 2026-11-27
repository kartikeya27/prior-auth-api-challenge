"""Protect final decisions and append-only audit history."""

from alembic import op

revision = "6b04a1d2c3e4"
down_revision = "16cc7306f502"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION protect_append_only_audit()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'Audit history is append-only'
                USING ERRCODE = '23514';
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER audit_events_append_only
        BEFORE UPDATE OR DELETE OR TRUNCATE
        ON audit_events
        FOR EACH STATEMENT
        EXECUTE FUNCTION protect_append_only_audit();
    """)

    op.execute("""
        CREATE FUNCTION protect_final_authorization()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF OLD.status = 'decided' THEN
                RAISE EXCEPTION
                    'Finalized authorization cannot be modified'
                    USING ERRCODE = '23514';
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;

            RETURN NEW;
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER authorization_final_protection
        BEFORE UPDATE OR DELETE
        ON authorization_requests
        FOR EACH ROW
        EXECUTE FUNCTION protect_final_authorization();
    """)

    op.execute("""
        CREATE FUNCTION protect_final_procedure()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            parent_id integer;
            parent_status text;
        BEGIN
            IF TG_OP = 'INSERT' THEN
                parent_id := NEW.request_id;
            ELSE
                parent_id := OLD.request_id;
            END IF;

            IF TG_OP = 'UPDATE' THEN
                IF NEW.request_id IS DISTINCT FROM OLD.request_id THEN
                    RAISE EXCEPTION
                        'Procedures cannot move between authorizations'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

            SELECT status
            INTO parent_status
            FROM authorization_requests
            WHERE id = parent_id
            FOR UPDATE;

            IF parent_status = 'decided' THEN
                RAISE EXCEPTION
                    'Finalized procedure cannot be modified'
                    USING ERRCODE = '23514';
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;

            RETURN NEW;
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER procedure_final_protection
        BEFORE INSERT OR UPDATE OR DELETE
        ON authorization_procedures
        FOR EACH ROW
        EXECUTE FUNCTION protect_final_procedure();
    """)

    op.execute("""
        CREATE FUNCTION prevent_business_truncate()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION
                'Protected business tables cannot be truncated'
                USING ERRCODE = '23514';
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER authorization_no_truncate
        BEFORE TRUNCATE
        ON authorization_requests
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_business_truncate();
    """)

    op.execute("""
        CREATE TRIGGER procedure_no_truncate
        BEFORE TRUNCATE
        ON authorization_procedures
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_business_truncate();
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER procedure_no_truncate
        ON authorization_procedures;
    """)

    op.execute("""
        DROP TRIGGER authorization_no_truncate
        ON authorization_requests;
    """)

    op.execute("""
        DROP TRIGGER procedure_final_protection
        ON authorization_procedures;
    """)

    op.execute("""
        DROP TRIGGER authorization_final_protection
        ON authorization_requests;
    """)

    op.execute("""
        DROP TRIGGER audit_events_append_only
        ON audit_events;
    """)

    op.execute("DROP FUNCTION prevent_business_truncate();")
    op.execute("DROP FUNCTION protect_final_procedure();")
    op.execute("DROP FUNCTION protect_final_authorization();")
    op.execute("DROP FUNCTION protect_append_only_audit();")
