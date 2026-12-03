from urllib.parse import urlencode
import httpx
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from app.core.config import settings
from app.core.database import supabase

router = APIRouter(prefix="/api/oauth", tags=["Integrations"])


def encrypt_token(raw_token: str) -> str:
    if not settings.FERNET_SECRET_KEY:
        return raw_token
    return Fernet(settings.FERNET_SECRET_KEY.encode()).encrypt(raw_token.encode()).decode()


@router.get("/connections")
def list_connections():
    res = (
        supabase.table("app_connections")
        .select("connection_id, provider, account_label, status, created_at")
        .eq("user_id", settings.DEMO_USER_ID)
        .execute()
    )
    return res.data


@router.get("/{provider}/login")
def oauth_login(provider: str):
    redirect_uri = f"{settings.BACKEND_URL}/api/oauth/{provider}/callback"

    if provider == "slack":
        params = urlencode(
            {
                "client_id": settings.SLACK_CLIENT_ID,
                "scope": "chat:write,channels:read",
                "redirect_uri": redirect_uri,
            }
        )
        return RedirectResponse(f"https://slack.com/oauth/v2/authorize?{params}")

    if provider == "google":
        params = urlencode(
            {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "access_type": "offline",
                "prompt": "consent",
                "scope": " ".join(
                    [
                        "https://www.googleapis.com/auth/gmail.send",
                        "https://www.googleapis.com/auth/calendar.events",
                        "https://www.googleapis.com/auth/spreadsheets",
                        "https://www.googleapis.com/auth/drive.file",
                    ]
                ),
            }
        )
        return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")

    if provider == "notion":
        # Internal integration token shortcut for instant setup
        if not settings.NOTION_API_KEY:
            raise HTTPException(status_code=400, detail="NOTION_API_KEY not set in .env")
        supabase.table("app_connections").upsert(
            {
                "user_id": settings.DEMO_USER_ID,
                "provider": "notion",
                "account_label": "Droplet Dev Workspace",
                "encrypted_access_token": encrypt_token(settings.NOTION_API_KEY),
                "status": "connected",
            },
            on_conflict="user_id,provider",
        ).execute()
        return RedirectResponse(f"{settings.FRONTEND_URL}?connected=notion")

    raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")


@router.get("/{provider}/callback")
async def oauth_callback(provider: str, code: str):
    redirect_uri = f"{settings.BACKEND_URL}/api/oauth/{provider}/callback"

    async with httpx.AsyncClient() as client:
        if provider == "slack":
            resp = await client.post(
                "https://slack.com/api/oauth.v2.access",
                data={
                    "client_id": settings.SLACK_CLIENT_ID,
                    "client_secret": settings.SLACK_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
            )
            data = resp.json()
            if not data.get("ok"):
                raise HTTPException(status_code=400, detail=data.get("error", "Slack OAuth failed"))
            access_token = data["access_token"]
            refresh_token = None
            label = data.get("team", {}).get("name", "Slack Workspace")

        elif provider == "google":
            resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
            )
            data = resp.json()
            if "access_token" not in data:
                raise HTTPException(status_code=400, detail=data.get("error_description", "Google OAuth failed"))
            access_token = data["access_token"]
            refresh_token = data.get("refresh_token")
            label = "Google Workspace"
        else:
            raise HTTPException(status_code=400, detail="Unsupported provider")

    supabase.table("app_connections").upsert(
        {
            "user_id": settings.DEMO_USER_ID,
            "provider": provider,
            "account_label": label,
            "encrypted_access_token": encrypt_token(access_token),
            "encrypted_refresh_token": encrypt_token(refresh_token) if refresh_token else None,
            "status": "connected",
        },
        on_conflict="user_id,provider",
    ).execute()

    return RedirectResponse(f"{settings.FRONTEND_URL}?connected={provider}")