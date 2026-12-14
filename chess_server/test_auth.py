"""Check Auth0 token verification and the server's OAuth resource-server behavior over HTTP."""

import asyncio
import importlib.util
from pathlib import Path
import time
import unittest
from unittest import mock

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from starlette.testclient import TestClient

from auth_config import AuthConfig
from token_verifier import Auth0TokenVerifier

ISSUER = "https://chess-test.us.auth0.com/"
RESOURCE = "https://chess.example/mcp"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ACCEPT = {"Accept": "application/json, text/event-stream"}
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
}


def make_token(key=KEY, **overrides) -> str:
    claims = {"iss": ISSUER, "aud": [RESOURCE, f"{ISSUER}userinfo"], "sub": "auth0|player", "azp": "client-1",
              "exp": int(time.time()) + 300, "scope": "openid chess:play"}
    claims.update(overrides)
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256")


def load_server(env: dict[str, str]):
    """Import a fresh copy of the server with the given environment, using the local test key."""
    with mock.patch.dict("os.environ", env):
        spec = importlib.util.spec_from_file_location("mcp_server_with_auth", Path(__file__).with_name("mcp_server.py"))
        server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(server)
    server.token_verifier.key_for = lambda token: KEY.public_key()
    return server


class TokenVerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.verifier = Auth0TokenVerifier(AuthConfig(ISSUER, RESOURCE, []), key_for=lambda token: KEY.public_key())

    def verify(self, token: str):
        return asyncio.run(self.verifier.verify_token(token))

    def test_accepts_a_token_for_this_server_and_reads_its_scopes(self) -> None:
        access = self.verify(make_token(permissions=["chess:admin"]))
        self.assertEqual((access.client_id, access.subject, access.resource), ("client-1", "auth0|player", RESOURCE))
        self.assertEqual(access.scopes, ["chess:admin", "chess:play", "openid"])

    def test_rejects_expired_foreign_and_forged_tokens(self) -> None:
        for name, token in (
            ("expired", make_token(exp=int(time.time()) - 60)),
            ("wrong audience", make_token(aud="https://other.example/mcp")),
            ("wrong issuer", make_token(iss="https://evil.auth0.com/")),
            ("other signing key", make_token(key=OTHER_KEY)),
            ("no expiry", make_token(exp=None)),
            ("not a jwt", "not-a-token"),
        ):
            with self.subTest(name):
                self.assertIsNone(self.verify(token))



class ServerAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        # A server's HTTP session manager runs once, so each test loads its own server.
        env = {"AUTH0_DOMAIN": "chess-test.us.auth0.com", "MCP_RESOURCE_URL": RESOURCE, "REQUIRED_SCOPES": "chess:play"}
        self.server = load_server(env)

    def client(self) -> TestClient:
        return TestClient(self.server.mcp.streamable_http_app(), base_url="http://localhost")

    def post(self, client: TestClient, token: str | None):
        headers = {**ACCEPT, **({"Authorization": f"Bearer {token}"} if token else {})}
        return client.post("/mcp", json=INITIALIZE, headers=headers)

    def test_missing_or_bad_token_gets_401_pointing_to_the_metadata(self) -> None:
        with self.client() as client:
            for token in (None, make_token(aud="https://other.example/mcp")):
                response = self.post(client, token)
                self.assertEqual(response.status_code, 401)
                header = response.headers["www-authenticate"]
                self.assertTrue(header.startswith("Bearer "))
                self.assertIn('resource_metadata="https://chess.example/.well-known/oauth-protected-resource/mcp"', header)

    def test_token_in_query_string_is_ignored(self) -> None:
        with self.client() as client:
            response = client.post(f"/mcp?access_token={make_token()}", json=INITIALIZE, headers=ACCEPT)
            self.assertEqual(response.status_code, 401)

    def test_valid_token_reaches_the_tools_and_missing_scope_gets_403(self) -> None:
        with self.client() as client:
            self.assertEqual(self.post(client, make_token()).status_code, 200)
            self.assertEqual(self.post(client, make_token(scope="openid")).status_code, 403)

    def test_metadata_names_this_server_and_auth0(self) -> None:
        expected = {"resource": RESOURCE, "authorization_servers": [ISSUER], "scopes_supported": ["chess:play"]}
        with self.client() as client:
            for path in ("/.well-known/oauth-protected-resource/mcp", "/.well-known/oauth-protected-resource"):
                with self.subTest(path):
                    response = client.get(path, headers={"Origin": "https://inspector.example"})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual({k: response.json()[k] for k in expected}, expected)
                    self.assertEqual(response.headers["access-control-allow-origin"], "*")


class AuthConfigTests(unittest.TestCase):
    def from_env(self, **env: str) -> AuthConfig | None:
        with mock.patch.dict("os.environ", env, clear=True):
            return AuthConfig.from_env()

    def test_auth_stays_off_without_settings_and_needs_both_to_turn_on(self) -> None:
        self.assertIsNone(self.from_env())
        config = self.from_env(AUTH0_DOMAIN="chess-test.us.auth0.com", MCP_RESOURCE_URL=RESOURCE, REQUIRED_SCOPES="a, b")
        self.assertEqual(config, AuthConfig(ISSUER, RESOURCE, ["a", "b"]))
        for env in ({"AUTH0_DOMAIN": "chess-test.us.auth0.com"}, {"MCP_RESOURCE_URL": RESOURCE},
                    {"AUTH0_DOMAIN": "https://chess-test.us.auth0.com", "MCP_RESOURCE_URL": RESOURCE}):
            with self.subTest(env), self.assertRaises(SystemExit):
                self.from_env(**env)

    def test_resource_url_must_be_canonical(self) -> None:
        for url in ("http://chess.example/mcp", "https://Chess.example/mcp", "https://chess.example/mcp/",
                    "https://chess.example:443/mcp", "https://chess.example/mcp#x", "https://chess.example/mcp?x=1"):
            with self.subTest(url), self.assertRaises(SystemExit):
                self.from_env(AUTH0_DOMAIN="chess-test.us.auth0.com", MCP_RESOURCE_URL=url)
