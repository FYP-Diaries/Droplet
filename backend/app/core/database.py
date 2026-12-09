"""Database access.

Two ways to talk to Supabase:

* ``supabase`` (service role) bypasses Row Level Security. Only for
  server-side work that is not acting for a logged-in request, such as
  the run worker. Code using it must filter by user itself.
* ``user_db(user)`` acts as the logged-in user: their login token is
  forwarded, so Supabase applies Row Level Security and ``auth.uid()``
  is that user. Use it for every request a user makes.
"""

from collections.abc import Iterator

from fastapi import Depends
from postgrest import SyncPostgrestClient
from supabase import Client, create_client

from app.core.config import settings
from app.core.security import CurrentUser, get_current_user

supabase: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY,
)


def user_db(user: CurrentUser = Depends(get_current_user)) -> Iterator[SyncPostgrestClient]:
    """FastAPI dependency: a database client scoped to the logged-in user."""
    client = SyncPostgrestClient(
        f"{settings.supabase_base_url}/rest/v1",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {user.token}",
        },
    )
    try:
        yield client
    finally:
        client.aclose()  # sync close despite the name