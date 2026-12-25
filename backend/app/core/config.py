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

    # ------------------------------------------------------------------
    # Limits: every number the product promises, in one place.
    # The backend reads them from here and GET /api/limits sends them to
    # the front end, so a limit is never typed twice.
    # ------------------------------------------------------------------
    MAX_NODES_PER_WORKFLOW: int = 7
    # Runs and AI Agent calls share this daily allowance (D-15).
    DAILY_RUN_LIMIT: int = 15
    RUN_TIME_LIMIT_SECONDS: int = 180
    # Inputs and outputs stored with a run are trimmed above this size.
    MAX_STORED_BYTES: int = 100_000
    KEEP_RUNS_PER_WORKFLOW: int = 50
    MAX_LOOP_ITEMS: int = 50
    # Schedules (D-18): presets only, at most 3 switched on per person.
    MAX_ACTIVE_SCHEDULES: int = 3
    SCHEDULE_PRESETS: tuple[str, ...] = ("hourly", "daily", "weekly")
    # How often the scheduler looks for schedules that are due.
    SCHEDULER_TICK_SECONDS: int = 30
    # Set to false to run the backend without its scheduler (tests, a second worker).
    SCHEDULER_ENABLED: bool = True

    # OAuth & App Integrations
    SLACK_CLIENT_ID: str = ""
    SLACK_CLIENT_SECRET: str = ""
    # 12 Dec demo: every user posts through this one Slack bot token (lead's choice).
    SLACK_BOT_TOKEN: str = ""
    # Signs the events Slack sends to /api/events/slack (Basic Information page of the Slack app).
    SLACK_SIGNING_SECRET: str = ""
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
    # AI Agent step (D-28): Groq first, Gemini Flash-Lite as the backup.
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GEMINI_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434/v1"
    # Retrieval (D-29): the help pages are embedded with this model, 1024 numbers each.
    EMBED_MODEL: str = "qwen3-embedding:0.6b"
    EMBED_DIMENSIONS: int = 1024

    BACKEND_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Extra browser origins allowed to call the API, comma separated
    # (for example a Vercel preview address). FRONTEND_URL is always allowed.
    EXTRA_CORS_ORIGINS: str = ""

    @property
    def supabase_base_url(self) -> str:
        return self.SUPABASE_URL.rstrip("/")

    @property
    def cors_origins(self) -> list[str]:
        origins = [self.FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"]
        origins += [o.strip() for o in self.EXTRA_CORS_ORIGINS.split(",") if o.strip()]
        return list(dict.fromkeys(o.rstrip("/") for o in origins))

    def limits(self) -> dict:
        """The limits the front end shows (GET /api/limits)."""
        return {
            "max_steps": self.MAX_NODES_PER_WORKFLOW,
            "daily_runs": self.DAILY_RUN_LIMIT,
            "run_time_limit_seconds": self.RUN_TIME_LIMIT_SECONDS,
            "kept_runs_per_workflow": self.KEEP_RUNS_PER_WORKFLOW,
            "max_loop_items": self.MAX_LOOP_ITEMS,
            "max_active_schedules": self.MAX_ACTIVE_SCHEDULES,
            "schedule_presets": list(self.SCHEDULE_PRESETS),
        }


settings = Settings()