"""Auth routes. Sign-up, login and password reset happen in the browser
with Supabase Auth (Fayzan's screens); the backend only checks the login
token. These routes let the frontend confirm the token works, read the
user's profile, and keep the profile's timezone in step with the browser
(the daily run limit resets at midnight in that timezone)."""

from fastapi import APIRouter, Depends
from postgrest import SyncPostgrestClient

from app.core.database import user_db
from app.core.security import CurrentUser, get_current_user
from app.models.user import TimezoneUpdate

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.get("/me")
def me(
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    res = (
        db.table("profiles")
        .select("user_id,email,full_name,timezone,created_at")
        .eq("user_id", user.user_id)
        .maybe_single()
        .execute()
    )
    profile = res.data if res is not None else None
    return profile or {"user_id": user.user_id, "email": user.email}


@router.put("/timezone")
def set_timezone(
    body: TimezoneUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    db.table("profiles").update({"timezone": body.timezone}).eq("user_id", user.user_id).execute()
    return {"timezone": body.timezone}