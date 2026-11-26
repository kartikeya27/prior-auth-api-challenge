from datetime import date, datetime
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class ProcedureDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    procedure_id: int = Field(strict=True, gt=0)

    decision: Literal["approved", "denied"]

    reason: str | None = Field(
        default=None,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_reason(self) -> Self:
        if self.reason is not None:
            self.reason = self.reason.strip() or None

        if self.decision == "denied" and not self.reason:
            raise ValueError("A denial requires a nonblank reason.")

        return self


class FinalizeDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decisions: list[ProcedureDecisionInput] = Field(
        min_length=1,
        max_length=100,
    )

    @model_validator(mode="after")
    def validate_unique_procedures(self) -> Self:
        ids = [item.procedure_id for item in self.decisions]

        if len(ids) != len(set(ids)):
            raise ValueError("Each procedure must appear exactly once.")

        return self


class ReviewerProcedureView(BaseModel):
    id: int
    code_system: str
    procedure_code: str
    units: int
    decision: str
    decision_reason: str | None


class ReviewerRequestView(BaseModel):
    id: int
    member_id: int
    practice_id: int
    diagnosis_code: str
    service_date: date
    clinical_note: str | None
    status: str
    reviewer_id: str
    decided_at: datetime | None
    outcome: str | None
    procedures: list[ReviewerProcedureView]
