from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy import and_, func, select

from app.admin_schemas import (
    AdminRequestSummary,
    AdminRequestView,
    AuditEventView,
    ReassignmentInput,
    ReassignmentResponse,
    ReviewerWorkloadView,
)
from app.database import SessionLocal
from app.decision_schemas import ReviewerProcedureView
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
    ReviewerPatient,
    User,
)
from app.request_views import derive_outcome, procedure_view
from app.security import Principal, require_role

router = APIRouter(
    prefix="/v1/admin",
    tags=["Operations Admin"],
)

AdminUser = Annotated[
    Principal,
    Depends(require_role("admin")),
]


def not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail="Authorization request not found",
    )


def request_summary(
    request: AuthorizationRequest,
) -> AdminRequestSummary:
    return AdminRequestSummary(
        id=request.id,
        member_id=request.member_id,
        practice_id=request.practice_id,
        submitted_by=request.submitted_by,
        diagnosis_code=request.diagnosis_code,
        service_date=request.service_date,
        status=request.status,
        reviewer_id=request.reviewer_id,
        created_at=request.created_at,
        decided_at=request.decided_at,
    )


@router.get(
    "/requests",
    response_model=list[AdminRequestSummary],
)
def list_requests(
    principal: AdminUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AdminRequestSummary]:
    with SessionLocal() as session:
        requests = session.scalars(
            select(AuthorizationRequest)
            .order_by(AuthorizationRequest.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()

        return [request_summary(item) for item in requests]


@router.get(
    "/requests/{request_id}",
    response_model=AdminRequestView,
)
def get_request(
    request_id: int,
    principal: AdminUser,
) -> AdminRequestView:
    with SessionLocal() as session:
        statement = (
            select(
                AuthorizationRequest,
                AuthorizationProcedure,
            )
            .outerjoin(
                AuthorizationProcedure,
                AuthorizationProcedure.request_id == AuthorizationRequest.id,
            )
            .where(AuthorizationRequest.id == request_id)
            .order_by(AuthorizationProcedure.id)
        )

        rows = session.execute(statement).all()

        if not rows:
            raise not_found()

        request = rows[0][0]

        procedures = [procedure for _, procedure in rows if procedure is not None]

        return AdminRequestView(
            **request_summary(request).model_dump(),
            clinical_note=request.clinical_note,
            outcome=derive_outcome(
                request.status,
                [procedure_view(item) for item in procedures],
            ),
            procedures=[
                ReviewerProcedureView(
                    id=item.id,
                    code_system=item.code_system,
                    procedure_code=item.procedure_code,
                    units=item.units,
                    decision=item.decision,
                    decision_reason=item.decision_reason,
                )
                for item in procedures
            ],
        )


@router.get(
    "/requests/{request_id}/audit",
    response_model=list[AuditEventView],
)
def get_audit_history(
    request_id: int,
    principal: AdminUser,
) -> list[AuditEventView]:
    with SessionLocal() as session:
        if (
            session.get(
                AuthorizationRequest,
                request_id,
            )
            is None
        ):
            raise not_found()

        events = session.scalars(
            select(AuditEvent)
            .where(AuditEvent.request_id == request_id)
            .order_by(AuditEvent.id)
        ).all()

        return [
            AuditEventView(
                id=event.id,
                request_id=event.request_id,
                actor_id=event.actor_id,
                action=event.action,
                occurred_at=event.occurred_at,
                details=event.details,
            )
            for event in events
        ]


@router.post(
    "/requests/{request_id}/reassign",
    response_model=ReassignmentResponse,
)
def reassign_request(
    request_id: int,
    payload: ReassignmentInput,
    principal: AdminUser,
) -> ReassignmentResponse:
    with SessionLocal() as session, session.begin():
        request = session.scalar(
            select(AuthorizationRequest)
            .where(AuthorizationRequest.id == request_id)
            .with_for_update()
        )

        if request is None:
            raise not_found()

        if request.status != "in_review" or request.reviewer_id is None:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "REQUEST_NOT_REASSIGNABLE",
                    "message": (
                        "Only assigned requests that are in review may be reassigned."
                    ),
                },
            )

        target = session.get(
            User,
            payload.reviewer_id,
        )

        if target is None or target.role != "reviewer":
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_REVIEWER",
                    "message": ("Select an existing reviewer."),
                },
            )

        if target.id == request.reviewer_id:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "REVIEWER_ALREADY_ASSIGNED",
                    "message": ("This reviewer already owns the authorization."),
                },
            )

        conflict = session.get(
            ReviewerPatient,
            (target.id, request.member_id),
        )

        if conflict is not None:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "REVIEWER_CONFLICT_OF_INTEREST",
                    "message": ("The target reviewer treats this patient."),
                },
            )

        previous_reviewer_id = request.reviewer_id

        request.reviewer_id = target.id

        session.add(
            AuditEvent(
                request_id=request.id,
                actor_id=principal.user_id,
                action="reassigned",
                details={
                    "previous_reviewer_id": (previous_reviewer_id),
                    "new_reviewer_id": target.id,
                    "reason": payload.reason,
                    "status": request.status,
                },
            )
        )

        session.flush()

        return ReassignmentResponse(
            id=request.id,
            status=request.status,
            previous_reviewer_id=previous_reviewer_id,
            reviewer_id=target.id,
        )


@router.get(
    "/reviewer-workload",
    response_model=list[ReviewerWorkloadView],
)
def reviewer_workload(
    principal: AdminUser,
) -> list[ReviewerWorkloadView]:
    with SessionLocal() as session:
        statement = (
            select(
                User.id,
                func.count(AuthorizationRequest.id),
            )
            .outerjoin(
                AuthorizationRequest,
                and_(
                    AuthorizationRequest.reviewer_id == User.id,
                    AuthorizationRequest.status == "in_review",
                ),
            )
            .where(User.role == "reviewer")
            .group_by(User.id)
            .order_by(User.id)
        )

        rows = session.execute(statement).all()

        return [
            ReviewerWorkloadView(
                reviewer_id=user_id,
                open_requests=count,
            )
            for user_id, count in rows
        ]
