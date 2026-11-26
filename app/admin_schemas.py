from datetime import date, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
)

from app.decision_schemas import ReviewerProcedureView


class AdminRequestSummary(BaseModel):
    id: int
    member_id: int
    practice_id: int
    submitted_by: str
    diagnosis_code: str
    service_date: date
    status: str
    reviewer_id: str | None
    created_at: datetime
    decided_at: datetime | None


class AdminRequestView(AdminRequestSummary):
    clinical_note: str | None
    outcome: str | None
    procedures: list[ReviewerProcedureView]


class ReassignmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_id: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=64,
        ),
    ]

    reason: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=500,
        ),
    ]


class ReassignmentResponse(BaseModel):
    id: int
    status: str
    previous_reviewer_id: str
    reviewer_id: str


class AuditEventView(BaseModel):
    id: int
    request_id: int
    actor_id: str
    action: str
    occurred_at: datetime
    details: dict[str, object]


class ReviewerWorkloadView(BaseModel):
    reviewer_id: str
    open_requests: int
