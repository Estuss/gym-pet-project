from typing import Annotated

from fastapi import APIRouter, Depends

from app.users import User, current_active_user

exercises_router = APIRouter()


@exercises_router.get("/authenticated-route")
async def authenticated_route(
    user: Annotated[User, Depends(current_active_user)],
):
    return {"message": f"Hello {user.email}!"}
