from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy import select

from app.authorization_schemas import MemberRequestView
from app.database import SessionLocal
from app.models import AuthorizationRequest
from app.request_views import (
    load_request_rows,
    member_view,
)
from app.security import Principal, require_role

router = APIRouter(
    prefix="/v1/member",
    tags=["Member"],
)

MemberUser = Annotated[
    Principal,
    Depends(require_role("member")),
]


@router.get(
    "/requests",
    response_model=list[MemberRequestView],
)
def list_requests(
    principal: MemberUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[MemberRequestView]:
    with SessionLocal() as session:
        statement = (
            select(AuthorizationRequest)
            .where(AuthorizationRequest.member_id == principal.member_id)
            .order_by(AuthorizationRequest.id.desc())
            .limit(limit)
            .offset(offset)
        )

        return [
            member_view(request, procedures)
            for request, procedures in load_request_rows(
                session,
                statement,
            )
        ]


@router.get(
    "/requests/{request_id}",
    response_model=MemberRequestView,
)
def get_request(
    request_id: int,
    principal: MemberUser,
) -> MemberRequestView:
    with SessionLocal() as session:
        statement = select(AuthorizationRequest).where(
            AuthorizationRequest.id == request_id,
            AuthorizationRequest.member_id == principal.member_id,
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

        return member_view(
            request,
            procedures,
        )
