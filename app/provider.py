from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy import select

from app.authorization_schemas import (
    AuthorizationInput,
    ProviderRequestView,
)
from app.database import SessionLocal
from app.date_rules import local_today, one_year_later
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
    Coverage,
    Practice,
    PracticeMember,
)
from app.request_views import (
    load_request_rows,
    procedure_view,
    provider_view,
)
from app.security import Principal, require_role

router = APIRouter(
    prefix="/v1/provider",
    tags=["Provider"],
)

ProviderUser = Annotated[
    Principal,
    Depends(require_role("provider")),
]


def validation_error(
    code: str,
    message: str,
    field: str,
) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": code,
            "message": message,
            "field": field,
        },
    )


@router.post(
    "/requests",
    response_model=ProviderRequestView,
    status_code=201,
)
def submit_request(
    payload: AuthorizationInput,
    principal: ProviderUser,
) -> ProviderRequestView:
    with SessionLocal() as session, session.begin():
        practice = session.get(
            Practice,
            principal.practice_id,
        )

        if practice is None:
            raise HTTPException(
                status_code=403,
                detail="Provider practice unavailable",
            )

        relationship = session.get(
            PracticeMember,
            (practice.id, payload.member_id),
        )

        if relationship is None:
            raise validation_error(
                "PATIENT_NOT_LINKED",
                "Select a patient linked to your practice.",
                "member_id",
            )

        today = local_today(practice.timezone)

        if payload.service_date < today:
            raise validation_error(
                "SERVICE_DATE_IN_PAST",
                "Service date must not precede your practice's current date.",
                "service_date",
            )

        if payload.service_date > one_year_later(today):
            raise validation_error(
                "SERVICE_DATE_TOO_FAR",
                "Service date cannot be more than one year in the future.",
                "service_date",
            )

        coverage_exists = session.scalar(
            select(Coverage.id)
            .where(
                Coverage.member_id == payload.member_id,
                Coverage.start_date <= payload.service_date,
                Coverage.end_date >= payload.service_date,
            )
            .limit(1)
        )

        if coverage_exists is None:
            raise validation_error(
                "COVERAGE_INACTIVE",
                "Patient must have active coverage on the planned service date.",
                "service_date",
            )

        request = AuthorizationRequest(
            member_id=payload.member_id,
            practice_id=practice.id,
            submitted_by=principal.user_id,
            diagnosis_code=payload.diagnosis_code,
            service_date=payload.service_date,
            clinical_note=payload.clinical_note,
            status="pending",
        )

        session.add(request)
        session.flush()

        procedures = [
            AuthorizationProcedure(
                request_id=request.id,
                code_system=item.code_system,
                procedure_code=item.procedure_code,
                units=item.units,
            )
            for item in payload.procedures
        ]

        session.add_all(procedures)

        session.add(
            AuditEvent(
                request_id=request.id,
                actor_id=principal.user_id,
                action="submitted",
                details={
                    "status": "pending",
                    "procedure_count": len(procedures),
                },
            )
        )

        session.flush()

        return provider_view(
            request,
            [procedure_view(item) for item in procedures],
        )


@router.get(
    "/requests",
    response_model=list[ProviderRequestView],
)
def list_requests(
    principal: ProviderUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ProviderRequestView]:
    with SessionLocal() as session:
        statement = (
            select(AuthorizationRequest)
            .where(AuthorizationRequest.practice_id == principal.practice_id)
            .order_by(AuthorizationRequest.id.desc())
            .limit(limit)
            .offset(offset)
        )

        return [
            provider_view(request, procedures)
            for request, procedures in load_request_rows(
                session,
                statement,
            )
        ]


@router.get(
    "/requests/{request_id}",
    response_model=ProviderRequestView,
)
def get_request(
    request_id: int,
    principal: ProviderUser,
) -> ProviderRequestView:
    with SessionLocal() as session:
        statement = select(AuthorizationRequest).where(
            AuthorizationRequest.id == request_id,
            AuthorizationRequest.practice_id == principal.practice_id,
        )

        rows = load_request_rows(
            session,
            statement,
        )

        if not rows:
            raise HTTPException(
                status_code=404,
                detail="Authorization request not found",
            )

        request, procedures = rows[0]

        return provider_view(
            request,
            procedures,
        )
