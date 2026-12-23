"""Check that settings come from the environment and bad values stop startup with a clear message."""

import unittest
from unittest import mock

from your_move.config.settings import Settings

MONGODB_URI = "mongodb://mongo:27017/your_move"
LOCAL_HOSTS = ["127.0.0.1", "127.0.0.1:*", "localhost", "localhost:*"]


class SettingsTests(unittest.TestCase):
    def load(self, **env: str) -> Settings:
        with mock.patch.dict("os.environ", {"MONGODB_URI": MONGODB_URI, **env}, clear=True):
            return Settings.load()

    def test_defaults_run_locally_over_stdio(self) -> None:
        settings = self.load(TRANSPORT="", PUBLIC_HOST="", AUTH0_DOMAIN="tenant.us.auth0.com")
        self.assertEqual((settings.transport, settings.bind_host, settings.public_hosts), ("stdio", "127.0.0.1", ()))
        self.assertEqual(settings.transport_security().allowed_hosts, LOCAL_HOSTS)

    def test_public_host_is_allowed_next_to_local_hosts(self) -> None:
        security = self.load(PUBLIC_HOST="chess.example").transport_security()
        self.assertEqual(security.allowed_hosts, [*LOCAL_HOSTS, "chess.example"])
        self.assertIn("https://chess.example", security.allowed_origins)

    def test_public_host_takes_a_comma_separated_list(self) -> None:
        security = self.load(PUBLIC_HOST="chess.example, play.example,").transport_security()
        self.assertEqual(security.allowed_hosts, [*LOCAL_HOSTS, "chess.example", "play.example"])
        self.assertIn("https://chess.example", security.allowed_origins)
        self.assertIn("https://play.example", security.allowed_origins)

    def test_repr_leaves_out_the_database_uri(self) -> None:
        settings = self.load(MONGODB_URI="mongodb://player:hunter2@mongo:27017/your_move")
        self.assertNotIn("hunter2", repr(settings))
        self.assertNotIn("mongodb_uri", repr(settings))

    def test_lists_every_problem_without_repeating_values(self) -> None:
        env = {"MONGODB_URI": "mongodb://player:hunter2@mongo:27017", "PUBLIC_HOST": "https://secret.example",
               "TRANSPORT": "smoke"}
        with mock.patch.dict("os.environ", env, clear=True), self.assertRaises(SystemExit) as stopped:
            Settings.load()
        problems = str(stopped.exception.code)
        for name in ("MONGODB_URI", "PUBLIC_HOST", "TRANSPORT"):
            self.assertIn(f"{name}:", problems)
        for value in ("hunter2", "secret.example", "smoke"):
            self.assertNotIn(value, problems)

    def test_mongodb_uri_is_required(self) -> None:
        with mock.patch.dict("os.environ", {}, clear=True), self.assertRaises(SystemExit) as stopped:
            Settings.load()
        self.assertIn("MONGODB_URI: Field required", str(stopped.exception.code))
