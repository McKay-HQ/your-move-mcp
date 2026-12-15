"""Verify Auth0 access tokens for the Streamable HTTP server."""

import asyncio
from collections.abc import Callable

import jwt
from mcp.server.auth.provider import AccessToken

from your_move.auth.auth_config import AuthConfig


class Auth0TokenVerifier:
    """Accept RS256 JWTs from the Auth0 issuer whose audience includes this server's URL."""

    def __init__(self, config: AuthConfig, key_for: Callable[[str], object] | None = None) -> None:
        self._config = config
        # Fetch signing keys from Auth0's JWKS, cached by PyJWT. Tests pass their own key.
        self.key_for = key_for or jwt.PyJWKClient(config.jwks_url).get_signing_key_from_jwt

    async def verify_token(self, token: str) -> AccessToken | None:
        """Return the token's access details, or None so the SDK answers 401."""
        try:
            key = await asyncio.to_thread(self.key_for, token)
            claims = jwt.decode(
                token,
                getattr(key, "key", key),
                algorithms=["RS256"],
                audience=self._config.resource_url,
                issuer=self._config.issuer,
                options={"require": ["exp", "iss", "aud"]},
            )
        except (jwt.PyJWTError, ValueError):
            return None
        return AccessToken(
            token=token,
            client_id=str(claims.get("azp") or claims.get("client_id") or ""),
            scopes=self._scopes(claims),
            expires_at=claims["exp"],
            resource=self._config.resource_url,
            subject=claims.get("sub"),
            claims=claims,
        )

    @staticmethod
    def _scopes(claims: dict) -> list[str]:
        """Collect scopes from the standard scope claim and Auth0's RBAC permissions claim."""
        scopes = str(claims.get("scope", "")).split()
        permissions = claims.get("permissions", [])
        return sorted(set(scopes) | set(permissions if isinstance(permissions, list) else []))
