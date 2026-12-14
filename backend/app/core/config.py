from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_SERVICE_ROLE_KEY: str

    # Only needed if the Supabase project still signs logins with the
    # legacy shared secret (HS256). Projects on the newer signing keys
    # (ES256/RS256) are checked against the public JWKS and need no secret.
    SUPABASE_JWT_SECRET: str = ""

    # Deprecated: kept only so the integrations routes keep working until
    # they move to per-user logins. Workflow routes no longer use it.
    DEMO_USER_ID: str = ""

    # Workflow limits (Baseline v1: kept as settings, not hard-coded)
    MAX_NODES_PER_WORKFLOW: int = 7
    DAILY_RUN_LIMIT: int = 15

    # OAuth & App Integrations
    SLACK_CLIENT_ID: str = ""
    SLACK_CLIENT_SECRET: str = ""
    # 12 Dec demo: every user posts through this one Slack bot token (lead's choice).
    SLACK_BOT_TOKEN: str = ""
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    # 16 Dec review: Drive and Sheets run as one developer Google account (lead's choice).
    # Get it once with scripts/google_refresh_token.py (docs/google-setup.md).
    GOOGLE_REFRESH_TOKEN: str = ""
    NOTION_CLIENT_ID: str = ""
    NOTION_API_KEY: str = ""

    # Security & AI
    FERNET_SECRET_KEY: str = ""
    OPENAI_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434/v1"

    BACKEND_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def supabase_base_url(self) -> str:
        return self.SUPABASE_URL.rstrip("/")


settings = Settings()