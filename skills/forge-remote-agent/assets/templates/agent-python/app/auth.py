"""Forge Invocation Token (FIT) verification.

Jira sends a FIT in the Authorization header of every request to the remote. It is a JWT signed by
Forge: issuer `forge/invocation-token`, audience `ari:cloud:ecosystem::app/<your app id>`, keys at
the Forge JWKS URL. Anything that fails these checks must be rejected before the body is read.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import jwt
from jwt import PyJWKClient

from .config import Settings

log = logging.getLogger("agent.auth")

ISSUER = "forge/invocation-token"


class AuthError(Exception):
    pass


@dataclass
class Invocation:
    """What the verified token says about the caller. Tokens themselves are never logged."""

    verified: bool
    installation_id: str | None = None
    cloud_id: str | None = None
    api_base_url: str | None = None
    environment: str | None = None
    principal: str | None = None
    user_token: str | None = field(default=None, repr=False)
    system_token: str | None = field(default=None, repr=False)

    def log_fields(self) -> dict:
        return {
            "verified": self.verified,
            "installationId": self.installation_id,
            "cloudId": self.cloud_id,
            "environment": self.environment,
            "principal": self.principal,
            "hasUserToken": bool(self.user_token),
            "hasSystemToken": bool(self.system_token),
        }


def _cloud_id(claims: dict) -> str | None:
    ctx = claims.get("context") or {}
    if ctx.get("cloudId"):
        return ctx["cloudId"]
    app = claims.get("app") or {}
    for item in (app.get("installation") or {}).get("contexts") or app.get("installationContexts") or []:
        if isinstance(item, dict) and item.get("cloudId"):
            return item["cloudId"]
    return None


class FitVerifier:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._jwks = PyJWKClient(settings.jwks_url, cache_keys=True, lifespan=900) if settings.auth_mode == "fit" else None

    def verify(self, headers) -> Invocation:
        user_token = headers.get("x-forge-oauth-user")
        system_token = headers.get("x-forge-oauth-system")
        if self.settings.auth_mode == "none":
            return Invocation(verified=False, user_token=user_token, system_token=system_token)

        auth = headers.get("authorization", "")
        scheme, _, token = auth.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise AuthError("missing bearer token")
        try:
            key = self._jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                audience=self.settings.app_ari,
                issuer=ISSUER,
                options={"require": ["exp", "iss", "aud"]},
                leeway=30,
            )
        except jwt.PyJWTError as exc:
            raise AuthError(f"invalid invocation token: {type(exc).__name__}") from exc

        app = claims.get("app") or {}
        if app.get("id") != self.settings.app_ari:
            raise AuthError("invocation token app.id does not match FORGE_APP_ID")
        env = app.get("environment") or {}
        inv = Invocation(
            verified=True,
            installation_id=app.get("installationId"),
            cloud_id=_cloud_id(claims),
            api_base_url=app.get("apiBaseUrl") or app.get("apiBaseURL"),
            environment=env.get("type") or env.get("id"),
            principal=claims.get("principal"),
            user_token=user_token,
            system_token=system_token,
        )
        log.info("invocation token verified %s", inv.log_fields())
        return inv
