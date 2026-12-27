"""Per-user sign-in to apps: start, callback, refresh and revoke (Module IV).

Each user connects their own accounts. Droplet never holds a shared token.

  1. start(): the browser asks for a sign-in link and goes to the app.
  2. The app sends the user back to /api/connections/<provider>/callback.
  3. finish(): swaps the one-time code for tokens, looks up the account name,
     and saves the tokens encrypted (connections.save).
  4. refresh(): renews an access token shortly before it runs out.
  5. revoke(): tells the app to forget Droplet when the user disconnects.

The permissions asked for are collected from the app manifests, so one Google
sign-in asks for everything Gmail, Calendar, Drive, Sheets, Docs and Classroom need.

The client id and secret of each developer app come from backend/.env
(see docs/app-setup.md for how the lead creates them). The redirect address
registered with each app is <BACKEND_URL>/api/connections/<provider>/callback.
"""

import base64
import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import settings
from app.core.crypto import TokenCryptoError, decrypt_token, encrypt_token
from app.services.connectors import connections
from app.services.connectors.base import ConnectorError

STATE_TTL_SECONDS = 600  # a sign-in has 10 minutes to come back


class SignInSettings(BaseSettings):
    """Developer-app credentials, read from the same backend/.env as core/config.py."""

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    # "organizations" = work and school accounts only. Teams channel posts
    # don't work for personal Microsoft accounts, so they're left out.
    MICROSOFT_TENANT: str = "organizations"
    SLACK_CLIENT_ID: str = ""
    SLACK_CLIENT_SECRET: str = ""
    NOTION_CLIENT_ID: str = ""
    NOTION_CLIENT_SECRET: str = ""
    DISCORD_CLIENT_ID: str = ""
    DISCORD_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


creds = SignInSettings()


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    authorize_url: str
    token_url: str
    base_scopes: list[str] = field(default_factory=list)  # asked for on top of the apps' scopes
    scope_separator: str = " "
    scope_param: str = "scope"
    extra_params: dict[str, str] = field(default_factory=dict)
    pkce: bool = False
    token_auth: str = "body"  # "body": id and secret in the form; "basic": HTTP basic auth
    token_json: bool = False  # Notion wants a JSON body
    refreshes: bool = True  # the app hands out refresh tokens
    revoke_url: str | None = None

    @property
    def client_id(self) -> str:
        return getattr(creds, f"{self.id.upper()}_CLIENT_ID", "")

    @property
    def client_secret(self) -> str:
        return getattr(creds, f"{self.id.upper()}_CLIENT_SECRET", "")

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret)


def _ms(path: str) -> str:
    return f"https://login.microsoftonline.com/{creds.MICROSOFT_TENANT}/oauth2/v2.0/{path}"


PROVIDERS: dict[str, Provider] = {
    p.id: p
    for p in (
        Provider(
            "google",
            "Google",
            "https://accounts.google.com/o/oauth2/v2/auth",
            "https://oauth2.googleapis.com/token",
            base_scopes=["openid", "email"],
            extra_params={"access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"},
            pkce=True,
            revoke_url="https://oauth2.googleapis.com/revoke",
        ),
        Provider(
            "microsoft",
            "Microsoft",
            _ms("authorize"),
            _ms("token"),
            base_scopes=["offline_access", "User.Read"],
            pkce=True,
        ),
        Provider(
            "slack",
            "Slack",
            "https://slack.com/oauth/v2/authorize",
            "https://slack.com/api/oauth.v2.access",
            scope_separator=",",
            refreshes=False,
            revoke_url="https://slack.com/api/auth.revoke",
        ),
        Provider(
            "notion",
            "Notion",
            "https://api.notion.com/v1/oauth/authorize",
            "https://api.notion.com/v1/oauth/token",
            extra_params={"owner": "user"},
            token_auth="basic",
            token_json=True,
        ),
        Provider(
            "discord",
            "Discord",
            "https://discord.com/oauth2/authorize",
            "https://discord.com/api/oauth2/token",
            refreshes=False,  # the webhook address Discord gives never runs out
        ),
        Provider(
            "github",
            "GitHub",
            "https://github.com/login/oauth/authorize",
            "https://github.com/login/oauth/access_token",
            refreshes=False,
        ),
    )
}


def get_provider(provider_id: str) -> Provider:
    provider = PROVIDERS.get(provider_id)
    if provider is None:
        raise ConnectorError("not_found", "Droplet can't connect that app.")
    return provider


def redirect_uri(provider_id: str) -> str:
    return f"{settings.BACKEND_URL.rstrip('/')}/api/connections/{provider_id}/callback"


def scopes_for(provider_id: str) -> list[str]:
    """Every permission the provider's apps need. Apps with no step switched on ask for nothing yet."""
    from app.services.connectors.registry import (  # registry imports the app folders
        apps,
        is_live,
    )

    wanted = list(get_provider(provider_id).base_scopes)
    for manifest in apps().values():
        if manifest.sign_in.provider == provider_id and is_live(manifest):
            wanted += [s for s in manifest.sign_in.scopes if s not in wanted]
    return wanted


# ---- 1. start ------------------------------------------------------------------


def start(provider_id: str, user_id: str, return_to: str = "/apps") -> str:
    """The address to send the browser to, so the user can sign in to the app."""
    provider = get_provider(provider_id)
    if not provider.configured:
        raise ConnectorError(
            "app_server", f"{provider.name} sign-in isn't set up on this server yet. Add its client id and secret to backend/.env."
        )
    verifier = secrets.token_urlsafe(48) if provider.pkce else None
    state = _seal({"u": user_id, "p": provider_id, "v": verifier, "r": _safe_path(return_to), "t": int(time.time())})
    params = {
        "client_id": provider.client_id,
        "redirect_uri": redirect_uri(provider_id),
        "response_type": "code",
        "state": state,
        **provider.extra_params,
    }
    scopes = scopes_for(provider_id)
    if scopes:
        params[provider.scope_param] = provider.scope_separator.join(scopes)
    if verifier:
        params["code_challenge"] = _challenge(verifier)
        params["code_challenge_method"] = "S256"
    return f"{provider.authorize_url}?{urlencode(params)}"


# ---- 2 and 3. callback ------------------------------------------------------------


def read_state(provider_id: str, state: str) -> dict[str, Any]:
    """Checks the state Droplet sent out and returns it. Stops forged or stale callbacks."""
    try:
        data = json.loads(decrypt_token(state) or "{}")
    except (TokenCryptoError, ValueError) as exc:
        raise ConnectorError("auth", "This sign-in link isn't valid. Start again from the Connected apps page.") from exc
    if data.get("p") != provider_id or not data.get("u"):
        raise ConnectorError("auth", "This sign-in link isn't valid. Start again from the Connected apps page.")
    if time.time() - float(data.get("t", 0)) > STATE_TTL_SECONDS:
        raise ConnectorError("auth", "The sign-in took longer than 10 minutes. Start again from the Connected apps page.")
    return data


def finish(provider_id: str, code: str, state: dict[str, Any]) -> dict[str, Any]:
    """Swaps the code for tokens and saves the connection. Returns its public columns."""
    provider = get_provider(provider_id)
    data = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(provider_id)}
    if state.get("v"):
        data["code_verifier"] = state["v"]
    tokens = _token_request(provider, data)
    account = _account(provider_id, tokens)
    granted = tokens.get("scope")
    scopes = granted.replace(",", " ").split() if isinstance(granted, str) else scopes_for(provider_id)
    return connections.save(
        user_id=state["u"],
        provider=provider_id,
        access_token=account.pop("token", None) or tokens["access_token"],
        refresh_token=tokens.get("refresh_token") if provider.refreshes else None,
        expires_in=tokens.get("expires_in") if provider.refreshes else None,
        account_label=account.get("label"),
        external_account_id=account.get("id"),
        scopes=scopes,
    )


# ---- 4. refresh ---------------------------------------------------------------------


def refresh(provider_id: str, refresh_token: str) -> dict[str, Any]:
    """A new access token. An auth ConnectorError means the user must sign in again."""
    provider = get_provider(provider_id)
    return _token_request(provider, {"grant_type": "refresh_token", "refresh_token": refresh_token})


# ---- 5. revoke -------------------------------------------------------------------------


def revoke(row: dict[str, Any]) -> None:
    """Asks the app to forget Droplet's tokens. Best effort: a failure never blocks a disconnect."""
    provider = PROVIDERS.get(row.get("provider", ""))
    if provider is None or not provider.revoke_url:
        return
    try:
        token = decrypt_token(row.get("encrypted_refresh_token")) or decrypt_token(row.get("encrypted_access_token"))
        if not token:
            return
        with httpx.Client(timeout=10) as client:
            if provider.id == "slack":
                client.post(provider.revoke_url, headers={"Authorization": f"Bearer {token}"})
            else:
                client.post(provider.revoke_url, data={"token": token})
    except (TokenCryptoError, httpx.HTTPError):
        pass


# ---- helpers ------------------------------------------------------------------------------


def _token_request(provider: Provider, data: dict[str, str]) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"headers": {"Accept": "application/json"}}
    if provider.token_auth == "basic":
        kwargs["auth"] = (provider.client_id, provider.client_secret)
    else:
        data = {**data, "client_id": provider.client_id, "client_secret": provider.client_secret}
    if provider.token_json:
        kwargs["json"] = data
    else:
        kwargs["data"] = data
    try:
        with httpx.Client(timeout=20) as client:
            res = client.post(provider.token_url, **kwargs)
    except httpx.HTTPError as exc:
        raise ConnectorError("network", f"Droplet could not reach {provider.name} to sign in.") from exc
    try:
        body = res.json()
    except ValueError:
        body = {}
    error = body.get("error") if isinstance(body, dict) else None
    if res.status_code >= 400 or error or (provider.id == "slack" and not body.get("ok")):
        if error in ("invalid_grant", "invalid_token", "bad_refresh_token", "token_revoked", "invalid_code", "bad_verification_code"):
            raise ConnectorError("auth", f"{provider.name} didn't accept the sign-in. Connect {provider.name} again.")
        raise ConnectorError("auth", f"{provider.name} sign-in failed ({error or res.status_code}). Try connecting again.")
    if not body.get("access_token") and not (provider.id == "discord" and body.get("webhook")):
        raise ConnectorError("auth", f"{provider.name} didn't send back a token. Try connecting again.")
    return body


def _account(provider_id: str, tokens: dict[str, Any]) -> dict[str, Any]:
    """Who signed in, as {"id", "label"}, so the user can tell accounts apart.

    Discord is the odd one: the thing Droplet keeps is the channel's webhook
    address, returned as "token".
    """
    token = tokens.get("access_token", "")
    if provider_id == "slack":
        team = tokens.get("team") or {}
        return {"id": team.get("id"), "label": team.get("name")}
    if provider_id == "notion":
        return {"id": tokens.get("workspace_id") or tokens.get("bot_id"), "label": tokens.get("workspace_name")}
    if provider_id == "discord":
        hook = tokens.get("webhook") or {}
        # Discord sends the channel's id but not its name, so its last digits tell two channels apart.
        channel = str(hook.get("channel_id") or "")
        label = f"Discord channel ending {channel[-4:]}" if channel else "Discord channel"
        return {"id": hook.get("id"), "label": label, "token": hook.get("url")}
    urls = {
        "google": "https://openidconnect.googleapis.com/v1/userinfo",
        "microsoft": "https://graph.microsoft.com/v1.0/me",
        "github": "https://api.github.com/user",
    }
    try:
        with httpx.Client(timeout=10) as client:
            me = client.get(urls[provider_id], headers={"Authorization": f"Bearer {token}"}).json()
    except (httpx.HTTPError, ValueError, KeyError):
        return {"id": None, "label": None}
    label = me.get("email") or me.get("userPrincipalName") or me.get("login") or me.get("name")
    return {"id": str(me.get("sub") or me.get("id") or "") or None, "label": label}


def _seal(data: dict[str, Any]) -> str:
    return encrypt_token(json.dumps(data, separators=(",", ":"))) or ""


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def _safe_path(path: str) -> str:
    """Only a path on Droplet's own site, so a crafted link can't send users elsewhere."""
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/apps"
    return path