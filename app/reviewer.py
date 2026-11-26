from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy import select

from app.database import SessionLocal
from app.models import (
    AuditEvent,
    AuthorizationRequest,
    ReviewerPatient,
)
from app.reviewer_schemas import (
    ClaimResponse,
    QueueItem,
)
from app.security import Principal, require_role

router = APIRouter(
    prefix="/v1/reviewer",
    tags=["Reviewer"],
)

ReviewerUser = Annotated[
    Principal,
    Depends(require_role("reviewer")),
]


@router.get(
    "/queue",
    response_model=list[QueueItem],
)
def list_queue(
    principal: ReviewerUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[QueueItem]:
    with SessionLocal() as session:
        conflict = (
            select(ReviewerPatient.member_id)
            .where(
                ReviewerPatient.reviewer_id == principal.user_id,
                ReviewerPatient.member_id == AuthorizationRequest.member_id,
            )
            .exists()
        )

        statement = (
            select(AuthorizationRequest)
            .where(
                AuthorizationRequest.status == "pending",
                ~conflict,
            )
            .order_by(
                AuthorizationRequest.created_at,
                AuthorizationRequest.id,
            )
            .limit(limit)
            .offset(offset)
        )

        requests = session.scalars(statement).all()

        return [
            QueueItem(
                id=request.id,
                member_id=request.member_id,
                diagnosis_code=request.diagnosis_code,
                service_date=request.service_date,
                status=request.status,
            )
            for request in requests
        ]


@router.post(
    "/requests/{request_id}/claim",
    response_model=ClaimResponse,
)
def claim_request(
    request_id: int,
    principal: ReviewerUser,
) -> ClaimResponse:
    with SessionLocal() as session, session.begin():
        statement = (
            select(AuthorizationRequest)
            .where(AuthorizationRequest.id == request_id)
            .with_for_update()
        )

        request = session.scalar(statement)

        if request is None:
            raise HTTPException(
                status_code=404,
                detail="Authorization request not found",
            )

        conflict = session.get(
            ReviewerPatient,
            (principal.user_id, request.member_id),
        )

        if conflict is not None:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "REVIEWER_CONFLICT_OF_INTEREST",
                    "message": ("You cannot review a request for a patient you treat."),
                },
            )

        if request.status != "pending":
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "REQUEST_NOT_AVAILABLE",
                    "message": (
                        "This authorization is no longer available for claiming."
                    ),
                },
            )

        request.status = "in_review"
        request.reviewer_id = principal.user_id

        session.add(
            AuditEvent(
                request_id=request.id,
                actor_id=principal.user_id,
                action="claimed",
                details={
                    "previous_status": "pending",
                    "new_status": "in_review",
                    "reviewer_id": principal.user_id,
                },
            )
        )

        session.flush()

        return ClaimResponse(
            id=request.id,
            status=request.status,
            reviewer_id=principal.user_id,
        )
