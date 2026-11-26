import re
from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class ProcedureInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code_system: Literal["CPT", "HCPCS"]

    procedure_code: str = Field(
        min_length=5,
        max_length=5,
    )

    units: int = Field(
        strict=True,
        ge=1,
        le=30,
    )

    @model_validator(mode="after")
    def validate_procedure_code(self):
        patterns = {
            "CPT": r"(?:[0-9]{5}|[0-9]{4}[FTU])",
            "HCPCS": r"[A-Z][0-9]{4}",
        }

        if not re.fullmatch(
            patterns[self.code_system],
            self.procedure_code,
        ):
            raise ValueError(f"Invalid {self.code_system} code format")

        return self


class AuthorizationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_id: int = Field(strict=True, gt=0)

    diagnosis_code: str = Field(pattern=r"^[A-Z][0-9][A-Z0-9](?:\.[A-Z0-9]{1,4})?$")

    service_date: date

    clinical_note: str | None = Field(
        default=None,
        max_length=4000,
    )

    procedures: list[ProcedureInput] = Field(
        min_length=1,
        max_length=100,
    )


class ProcedureView(BaseModel):
    id: int
    code_system: str
    procedure_code: str
    units: int
    decision: str


class MemberRequestView(BaseModel):
    id: int
    member_id: int
    service_date: date
    status: str
    outcome: str | None
    procedures: list[ProcedureView]


class ProviderRequestView(BaseModel):
    id: int
    member_id: int
    practice_id: int
    diagnosis_code: str
    service_date: date
    clinical_note: str | None
    status: str
    outcome: str | None
    procedures: list[ProcedureView]
