from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.decision_schemas import (
    FinalizeDecisionInput,
    ReviewerProcedureView,
    ReviewerRequestView,
)
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
    ReviewerPatient,
)
from app.request_views import derive_outcome, procedure_view
from app.reviewer import ReviewerUser
from app.reviewer_schemas import QueueItem

router = APIRouter(
    prefix="/v1/reviewer",
    tags=["Reviewer"],
)


def not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail="Authorization request not found",
    )


def ensure_no_conflict(
    session: Session,
    reviewer_id: str,
    member_id: int,
) -> None:
    conflict = session.get(
        ReviewerPatient,
        (reviewer_id, member_id),
    )

    if conflict is not None:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "REVIEWER_CONFLICT_OF_INTEREST",
                "message": ("You cannot review a request for a patient you treat."),
            },
        )


def reviewer_view(
    request: AuthorizationRequest,
    procedures: list[AuthorizationProcedure],
) -> ReviewerRequestView:
    return ReviewerRequestView(
        id=request.id,
        member_id=request.member_id,
        practice_id=request.practice_id,
        diagnosis_code=request.diagnosis_code,
        service_date=request.service_date,
        clinical_note=request.clinical_note,
        status=request.status,
        reviewer_id=request.reviewer_id,
        decided_at=request.decided_at,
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
    "/requests",
    response_model=list[QueueItem],
)
def list_assigned_requests(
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

        requests = session.scalars(
            select(AuthorizationRequest)
            .where(
                AuthorizationRequest.reviewer_id == principal.user_id,
                ~conflict,
            )
            .order_by(AuthorizationRequest.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()

        return [
            QueueItem(
                id=item.id,
                member_id=item.member_id,
                diagnosis_code=item.diagnosis_code,
                service_date=item.service_date,
                status=item.status,
            )
            for item in requests
        ]


@router.get(
    "/requests/{request_id}",
    response_model=ReviewerRequestView,
)
def get_assigned_request(
    request_id: int,
    principal: ReviewerUser,
) -> ReviewerRequestView:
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
            .where(
                AuthorizationRequest.id == request_id,
                AuthorizationRequest.reviewer_id == principal.user_id,
            )
            .order_by(AuthorizationProcedure.id)
        )

        rows = session.execute(statement).all()

        if not rows:
            raise not_found()

        request = rows[0][0]

        ensure_no_conflict(
            session,
            principal.user_id,
            request.member_id,
        )

        procedures = [procedure for _, procedure in rows if procedure is not None]

        return reviewer_view(
            request,
            procedures,
        )


@router.post(
    "/requests/{request_id}/decision",
    response_model=ReviewerRequestView,
)
def finalize_decision(
    request_id: int,
    payload: FinalizeDecisionInput,
    principal: ReviewerUser,
) -> ReviewerRequestView:
    with SessionLocal() as session, session.begin():
        request = session.scalar(
            select(AuthorizationRequest)
            .where(
                AuthorizationRequest.id == request_id,
            )
            .with_for_update()
        )

        if request is None:
            raise not_found()

        if request.reviewer_id != principal.user_id:
            raise not_found()

        if request.status == "decided":
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "DECISION_ALREADY_FINAL",
                    "message": ("Final decisions cannot be changed."),
                },
            )

        if request.status != "in_review":
            raise HTTPException(
                status_code=409,
                detail="Request is not in review",
            )

        ensure_no_conflict(
            session,
            principal.user_id,
            request.member_id,
        )

        procedures = list(
            session.scalars(
                select(AuthorizationProcedure)
                .where(
                    AuthorizationProcedure.request_id == request.id,
                )
                .order_by(AuthorizationProcedure.id)
            ).all()
        )

        expected_ids = {item.id for item in procedures}

        submitted = {item.procedure_id: item for item in payload.decisions}

        if not expected_ids or (expected_ids != set(submitted)):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INCOMPLETE_PROCEDURE_DECISIONS",
                    "message": (
                        "Submit exactly one decision "
                        "for every procedure in this request."
                    ),
                },
            )

        for procedure in procedures:
            decision = submitted[procedure.id]

            procedure.decision = decision.decision
            procedure.decision_reason = decision.reason

        # Persist child decisions before finalizing the parent.
        session.flush()

        request.status = "decided"
        request.decided_at = datetime.now(UTC)

        outcome = derive_outcome(
            request.status,
            [procedure_view(item) for item in procedures],
        )

        session.add(
            AuditEvent(
                request_id=request.id,
                actor_id=principal.user_id,
                action="decision_finalized",
                details={
                    "previous_status": "in_review",
                    "new_status": "decided",
                    "outcome": outcome,
                    "decisions": [
                        {
                            "procedure_id": item.id,
                            "decision": item.decision,
                        }
                        for item in procedures
                    ],
                },
            )
        )

        session.flush()

        return reviewer_view(
            request,
            procedures,
        )
