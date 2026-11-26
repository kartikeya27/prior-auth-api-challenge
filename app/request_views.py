from sqlalchemy import Select, select
from sqlalchemy.orm import Session, aliased

from app.authorization_schemas import (
    MemberRequestView,
    ProcedureView,
    ProviderRequestView,
)
from app.models import (
    AuthorizationProcedure,
    AuthorizationRequest,
)


def procedure_view(
    procedure: AuthorizationProcedure,
) -> ProcedureView:
    return ProcedureView(
        id=procedure.id,
        code_system=procedure.code_system,
        procedure_code=procedure.procedure_code,
        units=procedure.units,
        decision=procedure.decision,
    )


def load_request_rows(
    session: Session,
    statement: Select,
) -> list[tuple[AuthorizationRequest, list[ProcedureView]]]:
    request_row = aliased(
        AuthorizationRequest,
        statement.subquery(),
    )

    query = (
        select(
            request_row,
            AuthorizationProcedure,
        )
        .outerjoin(
            AuthorizationProcedure,
            AuthorizationProcedure.request_id == request_row.id,
        )
        .order_by(
            request_row.id.desc(),
            AuthorizationProcedure.id,
        )
    )

    grouped = {}

    for request, procedure in session.execute(query):
        if request.id not in grouped:
            grouped[request.id] = (request, [])

        if procedure is not None:
            grouped[request.id][1].append(procedure_view(procedure))

    return list(grouped.values())


def derive_outcome(
    status: str,
    procedures: list[ProcedureView],
) -> str | None:
    if status != "decided" or not procedures:
        return None

    decisions = {item.decision for item in procedures}

    if "pending" in decisions:
        return None

    if decisions == {"approved"}:
        return "approved"

    if decisions == {"denied"}:
        return "denied"

    return "partially_approved"


def member_view(
    request: AuthorizationRequest,
    procedures: list[ProcedureView],
) -> MemberRequestView:
    return MemberRequestView(
        id=request.id,
        member_id=request.member_id,
        service_date=request.service_date,
        status=request.status,
        outcome=derive_outcome(
            request.status,
            procedures,
        ),
        procedures=procedures,
    )


def provider_view(
    request: AuthorizationRequest,
    procedures: list[ProcedureView],
) -> ProviderRequestView:
    return ProviderRequestView(
        id=request.id,
        member_id=request.member_id,
        practice_id=request.practice_id,
        diagnosis_code=request.diagnosis_code,
        service_date=request.service_date,
        clinical_note=request.clinical_note,
        status=request.status,
        outcome=derive_outcome(
            request.status,
            procedures,
        ),
        procedures=procedures,
    )
