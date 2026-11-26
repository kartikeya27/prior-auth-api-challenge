from datetime import date

from pydantic import BaseModel


class QueueItem(BaseModel):
    id: int
    member_id: int
    diagnosis_code: str
    service_date: date
    status: str


class ClaimResponse(BaseModel):
    id: int
    status: str
    reviewer_id: str
