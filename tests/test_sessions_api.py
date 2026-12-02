import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from src.api import app
from src.core.dependencies import get_learner_id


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
        migration = Path(__file__).resolve().parents[1] / "migrations" / "001_sessions.sql"
        connection.execute(migration.read_bytes())
        self.database = connection

        env_patch = patch.dict(os.environ, {
            "DATABASE_URL": make_conninfo(test_url, options=f"-c search_path={schema}")
        })
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_seeded_learner_can_reopen_a_session_from_a_new_client(self):
        with TestClient(app) as client:
            response = client.post("/sessions")
            self.assertEqual(response.status_code, 201)
            session = response.json()
            self.assertEqual(session["language"], "de")
            self.assertEqual(client.get("/sessions").json(), [session])

        with TestClient(app) as client:
            response = client.get(f"/sessions/{session['id']}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {**session, "transcript": []})

    def test_another_learner_cannot_list_or_reopen_a_session(self):
        other_learner = uuid4()
        self.database.execute("INSERT INTO learners (id) VALUES (%s)", (other_learner,))
        with TestClient(app) as client:
            owner_session_id = client.post("/sessions").json()["id"]

            with patch.dict(app.dependency_overrides, {get_learner_id: lambda: other_learner}):
                other_session = client.post("/sessions").json()
                self.assertEqual(client.get("/sessions").json(), [other_session])
                forbidden = client.get(f"/sessions/{owner_session_id}")
                missing = client.get(f"/sessions/{uuid4()}")
                self.assertEqual(forbidden.status_code, 404)
                self.assertEqual(forbidden.json(), missing.json())

    def test_lists_by_activity_and_reopens_messages_in_transcript_order(self):
        with TestClient(app) as client:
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
        with patch.dict(os.environ, {"DATABASE_URL": ""}), TestClient(app) as client:
            response = client.get("/sessions")
        self.assertEqual(response.status_code, 503)
