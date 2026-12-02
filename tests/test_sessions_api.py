import os
import unittest
from pathlib import Path
from time import time
from unittest.mock import patch
from uuid import UUID, uuid4

import jwt
import psycopg
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from src.api import app

ISSUER = "https://tuttly-test.clerk.accounts.dev"
ORIGIN = "http://localhost:3000"
SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CLERK_ENV = {
    "CLERK_ISSUER": ISSUER,
    "CLERK_AUTHORIZED_PARTIES": ORIGIN,
    "CLERK_JWT_KEY": SIGNING_KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode(),
}


def signed_headers(subject="user_owner", *, signing_key=SIGNING_KEY, **claims):
    now = int(time())
    token = jwt.encode({
        "iss": ISSUER, "azp": ORIGIN, "sub": subject, "sid": "sess_test",
        "iat": now, "nbf": now, "exp": now + 60, **claims,
    }, signing_key, algorithm="RS256")
    return {"Authorization": f"Bearer {token}"}


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL to run PostgreSQL tests")
class SessionTests(unittest.TestCase):
    def setUp(self):
        test_url = os.environ["TEST_DATABASE_URL"]
        connection = psycopg.connect(test_url, autocommit=True)
        self.addCleanup(connection.close)
        schema = f"test_{uuid4().hex}"
        identifier = sql.Identifier(schema)
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(identifier))
        self.addCleanup(connection.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(identifier))
        self.addCleanup(connection.rollback)
        connection.execute(sql.SQL("SET search_path TO {}").format(identifier))
        migrations = Path(__file__).resolve().parents[1] / "migrations"
        for migration in sorted(migrations.glob("*.sql")):
            connection.execute(migration.read_bytes())
        self.database = connection

        env_patch = patch.dict(os.environ, {
            **CLERK_ENV,
            "DATABASE_URL": make_conninfo(test_url, options=f"-c search_path={schema}")
        })
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_authenticated_user_can_reopen_a_session_from_a_new_client(self):
        with TestClient(app, headers=signed_headers()) as client:
            response = client.post("/sessions")
            self.assertEqual(response.status_code, 201)
            session = response.json()
            self.assertEqual(session["language"], "de")
            self.assertEqual(client.get("/sessions").json(), [session])

        with TestClient(app, headers=signed_headers(sid="sess_new")) as client:
            response = client.get(f"/sessions/{session['id']}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {**session, "transcript": []})

    def test_another_user_cannot_list_or_reopen_a_session(self):
        with TestClient(app) as client:
            owner_session_id = client.post("/sessions", headers=signed_headers()).json()["id"]

            other_headers = signed_headers("user_other")
            other_session = client.post("/sessions", headers=other_headers).json()
            self.assertEqual(client.get("/sessions", headers=other_headers).json(), [other_session])
            forbidden = client.get(f"/sessions/{owner_session_id}", headers=other_headers)
            missing = client.get(f"/sessions/{uuid4()}", headers=other_headers)
            self.assertEqual(forbidden.status_code, 404)
            self.assertEqual(forbidden.json(), missing.json())

    def test_lists_by_activity_and_reopens_messages_in_transcript_order(self):
        with TestClient(app, headers=signed_headers()) as client:
            first = UUID(client.post("/sessions").json()["id"])
            second = UUID(client.post("/sessions").json()["id"])
            self.database.execute(
                "UPDATE sessions SET last_activity_at = now() + interval '1 minute' WHERE id = %s",
                (first,),
            )
            self.database.execute(
                """
                INSERT INTO session_messages (session_id, position, role, text)
                VALUES (%s, 1, 'assistant', 'Guten Morgen!'), (%s, 0, 'user', 'Hallo!')
                """,
                (first, first),
            )

            sessions = client.get("/sessions").json()
            self.assertEqual([row["id"] for row in sessions], [str(first), str(second)])
            transcript = client.get(f"/sessions/{first}").json()["transcript"]
            self.assertEqual([row["text"] for row in transcript], ["Hallo!", "Guten Morgen!"])


class StorageConfigurationTests(unittest.TestCase):
    def test_missing_database_configuration_returns_service_unavailable(self):
        with patch.dict(os.environ, {**CLERK_ENV, "DATABASE_URL": ""}), TestClient(app) as client:
            response = client.get("/sessions", headers=signed_headers())
        self.assertEqual(response.status_code, 503)


class AuthenticationTests(unittest.TestCase):
    def test_all_session_routes_require_a_bearer_token_before_accessing_storage(self):
        with patch.dict(os.environ, {"DATABASE_URL": ""}), TestClient(app) as client:
            for method, path in (
                ("POST", "/sessions"), ("GET", "/sessions"), ("GET", f"/sessions/{uuid4()}")
            ):
                with self.subTest(method=method, path=path):
                    response = client.request(method, path)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_invalid_tokens_are_rejected_before_accessing_storage(self):
        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        with patch.dict(os.environ, {**CLERK_ENV, "DATABASE_URL": ""}), TestClient(app) as client:
            cases = {
                "malformed": {"Authorization": "Bearer invalid"},
                "wrong signature": signed_headers(signing_key=other_key),
                "expired": signed_headers(exp=int(time()) - 60),
                "wrong issuer": signed_headers(iss="https://other.clerk.accounts.dev"),
                "wrong origin": signed_headers(azp="https://other.example"),
                "pending": signed_headers(sts="pending"),
                "no session": signed_headers(sid=None),
            }
            for label, headers in cases.items():
                with self.subTest(label=label):
                    self.assertEqual(client.get("/sessions", headers=headers).status_code, 401)

    def test_missing_clerk_configuration_fails_closed(self):
        with patch.dict(os.environ, {**CLERK_ENV, "CLERK_JWT_KEY": ""}), TestClient(app) as client:
            response = client.get("/sessions", headers=signed_headers())
        self.assertEqual(response.status_code, 503)
