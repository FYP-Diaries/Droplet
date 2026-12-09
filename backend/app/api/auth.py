"""Auth routes. Sign-up, login and password reset happen in the browser
with Supabase Auth (Fayzan's screens); the backend only checks the login
token. This route lets the frontend confirm the token works and read the
user's profile."""

from fastapi import APIRouter, Depends
from postgrest import SyncPostgrestClient

from app.core.database import user_db
from app.core.security import CurrentUser, get_current_user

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