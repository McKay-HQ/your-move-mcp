"""Configure the Streamable HTTP server as an OAuth resource server for an Auth0 tenant."""

from dataclasses import dataclass
import os
from urllib.parse import urlsplit

from mcp.server.auth.handlers.metadata import ProtectedResourceMetadataHandler
from mcp.server.auth.routes import cors_middleware
from mcp.server.auth.settings import AuthSettings
from mcp.shared.auth import ProtectedResourceMetadata
from starlette.types import ASGIApp


@dataclass(frozen=True)
class AuthConfig:
    """Where tokens come from (the Auth0 issuer), who they must be issued for (this server's URL), and the scopes."""

    issuer: str
    resource_url: str
    required_scopes: list[str]

    @classmethod
    def from_env(cls) -> "AuthConfig | None":
        """Read AUTH0_DOMAIN, MCP_RESOURCE_URL and REQUIRED_SCOPES. With neither of the first two set, auth stays off."""
        domain = os.environ.get("AUTH0_DOMAIN", "").strip()
        resource_url = os.environ.get("MCP_RESOURCE_URL", "").strip()
        if not domain and not resource_url:
            return None
        if not domain or not resource_url:
            raise SystemExit("Set both AUTH0_DOMAIN and MCP_RESOURCE_URL to turn on auth, or neither to leave it off.")
        if any(char in domain for char in ":/"):
            raise SystemExit(f"AUTH0_DOMAIN must be a bare hostname such as tenant.us.auth0.com, got {domain!r}.")
        cls._check_canonical(resource_url)
        scopes = os.environ.get("REQUIRED_SCOPES", "").replace(",", " ").split()
        return cls(f"https://{domain}/", resource_url, scopes)

    @staticmethod
    def _check_canonical(url: str) -> None:
        """Hosts compare the resource URL exactly, so require https, a lowercase host, and no port, slash or fragment."""
        parts = urlsplit(url)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.netloc != parts.netloc.lower()
            or parts.port is not None
            or parts.path.endswith("/")
            or parts.query
            or parts.fragment
        ):
            raise SystemExit(
                f"MCP_RESOURCE_URL must be the canonical MCP URL, such as https://example.ngrok-free.dev/mcp, got {url!r}."
            )

    @property
    def jwks_url(self) -> str:
        return f"{self.issuer}.well-known/jwks.json"

    def auth_settings(self) -> AuthSettings:
        """Settings for the SDK: act as a resource server for the issuer. The verifier checks the audience itself."""
        return AuthSettings(
            issuer_url=self.issuer,
            resource_server_url=self.resource_url,
            required_scopes=self.required_scopes or None,
            validate_token_resource=False,
        )

    def metadata_endpoint(self) -> ASGIApp:
        """Serve the protected resource metadata the way the SDK does at its own path, with CORS and caching."""
        metadata = ProtectedResourceMetadata(
            resource=self.resource_url,
            authorization_servers=[self.issuer],
            scopes_supported=self.required_scopes or None,
        )
        return cors_middleware(ProtectedResourceMetadataHandler(metadata).handle, ["GET", "OPTIONS"])
