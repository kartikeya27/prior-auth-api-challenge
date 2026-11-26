from fastapi import APIRouter
from pydantic import BaseModel

from app.security import CurrentUser

router = APIRouter(
    prefix="/v1",
    tags=["Identity"],
)


class IdentityResponse(BaseModel):
    user_id: str
    role: str
    member_id: int | None
    practice_id: int | None


@router.get(
    "/me",
    response_model=IdentityResponse,
)
def get_identity(
    principal: CurrentUser,
) -> IdentityResponse:
    return IdentityResponse(
        user_id=principal.user_id,
        role=principal.role,
        member_id=principal.member_id,
        practice_id=principal.practice_id,
    )
