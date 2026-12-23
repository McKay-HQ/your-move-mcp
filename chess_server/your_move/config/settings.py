"""Read the server's configuration from environment variables, once, at startup."""

from typing import Annotated, Literal
from urllib.parse import urlsplit

from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field, ValidationError, field_validator
from pydantic_core import PydanticCustomError
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Every setting the server reads, named as its environment variable. Empty values count as unset."""

    model_config = SettingsConfigDict(env_ignore_empty=True, extra="ignore", frozen=True)

    transport: Literal["stdio", "streamable-http"] = "stdio"
    bind_host: str = "127.0.0.1"
    # May hold a database password, so printing or logging the settings leaves it out.
    mongodb_uri: str = Field(repr=False)
    # Comma-separated in the environment. NoDecode keeps pydantic-settings from expecting JSON.
    public_hosts: Annotated[tuple[str, ...], NoDecode] = Field(
        default=(), validate_default=False, validation_alias="PUBLIC_HOST"
    )

    @classmethod
    def load(cls) -> "Settings":
        """Read the environment, or stop with one message that lists every problem and repeats no values."""
        try:
            return cls()
        except ValidationError as error:
            problems = "\n".join(f"  {cls._describe(problem)}" for problem in error.errors())
            raise SystemExit(f"The server cannot start because of its settings:\n{problems}") from None

    def transport_security(self) -> TransportSecuritySettings:
        """Allow local hosts, plus any public hosts."""
        allowed_hosts = ["127.0.0.1", "127.0.0.1:*", "localhost", "localhost:*"]
        allowed_origins = ["http://127.0.0.1:*", "http://localhost:*"]
        for host in self.public_hosts:
            allowed_hosts.append(host)
            allowed_origins.append(f"https://{host}")
        return TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts,
            allowed_origins=allowed_origins,
        )

    @field_validator("public_hosts", mode="before")
    @classmethod
    def _split_hostnames(cls, value: str) -> tuple[str, ...]:
        hosts = tuple(host.strip() for host in value.split(",") if host.strip())
        if any(char in host for host in hosts for char in ":/ "):
            raise PydanticCustomError(
                "bare_hostname", "must be a bare hostname, such as example.com, or a comma-separated list of them"
            )
        return hosts

    @field_validator("mongodb_uri")
    @classmethod
    def _check_mongodb_uri(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in ("mongodb", "mongodb+srv") or not parts.path.strip("/"):
            raise PydanticCustomError(
                "mongodb_uri", "must be a MongoDB URI that names a database, such as mongodb://mongo:27017/your_move"
            )
        return value

    @staticmethod
    def _describe(problem: dict) -> str:
        """Name the variable and the rule, never the value, which may be a secret such as a database password."""
        name = ".".join(str(part) for part in problem["loc"]).upper()
        return f"{name}: {problem['msg']}" if name else problem["msg"]
