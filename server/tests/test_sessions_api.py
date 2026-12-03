import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from logging import getLogger
from pathlib import Path
from threading import Event
from time import time
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import jwt
import psycopg
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from src.api import app
from src.core.generation.kernel import Kernel, KernelResult
from src.core.models.analytics.token_usage import GenerationMetadata
from src.core.models.chat.session import Session
from src.core.models.review.correction import Correction
from src.core.services.tutor_service import ChatbotContent, ReviewerContent, TutorService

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
class PostgresApiTestCase(unittest.TestCase):
    migrations_through = "999"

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
            if migration.name.split("_", 1)[0] <= self.migrations_through:
                connection.execute(migration.read_bytes())
        self.database = connection

        env_patch = patch.dict(os.environ, {
            **CLERK_ENV,
            "DATABASE_URL": make_conninfo(test_url, options=f"-c search_path={schema}")
        })
        env_patch.start()
        self.addCleanup(env_patch.stop)


class ChatTurnSchemaTests(PostgresApiTestCase):
    def test_correction_links_validate_source_and_preserve_feedback_after_deletion(self):
        owner_id, other_id = uuid4(), uuid4()
        self.database.execute("INSERT INTO users (id) VALUES (%s), (%s)", (owner_id, other_id))
        session_id = self.database.execute(
            "INSERT INTO sessions (user_id) VALUES (%s) RETURNING id", (owner_id,)
        ).fetchone()[0]
        turns = self.database.execute(
            """
            INSERT INTO chat_turns (session_id, user_message)
            VALUES (%s, 'Ich bin müde.'), (%s, 'Ich bin müde.')
            RETURNING id
            """,
            (session_id, session_id),
        ).fetchall()
        turn_id, second_turn_id = (row[0] for row in turns)
        insert_correction = """
            INSERT INTO corrections (user_id, position, original, corrected, explanation, category)
            VALUES (%s, 0, %s, 'war', 'Use the past tense.', %s)
            RETURNING id
        """
        insert_link = "INSERT INTO chat_turn_corrections VALUES (%s, %s)"

        with self.assertRaises(psycopg.errors.CheckViolation):
            self.database.execute(insert_correction, (owner_id, "bin", "invalid"))
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.database.execute(insert_correction, (owner_id, "\t", "grammar:tense"))
        for user_id, original in ((other_id, "bin"), (owner_id, "Bin")):
            correction_id = self.database.execute(
                insert_correction, (user_id, original, "grammar:tense")
            ).fetchone()[0]
            with self.assertRaises(psycopg.errors.CheckViolation):
                self.database.execute(insert_link, (turn_id, correction_id))

        correction_id = self.database.execute(
            insert_correction, (owner_id, "bin", "grammar:tense")
        ).fetchone()[0]
        self.database.execute(insert_link, (turn_id, correction_id))
        with self.assertRaises(psycopg.errors.UniqueViolation):
            self.database.execute(insert_link, (second_turn_id, correction_id))
        self.database.execute("DELETE FROM sessions WHERE id = %s", (session_id,))
        self.assertIsNone(self.database.execute(
            "SELECT turn_id FROM chat_turn_corrections WHERE correction_id = %s", (correction_id,)
        ).fetchone())
        self.assertIsNotNone(self.database.execute(
            "SELECT id FROM corrections WHERE id = %s", (correction_id,)
        ).fetchone())
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            self.database.execute("DELETE FROM users WHERE id = %s", (owner_id,))

    def test_turn_preserves_original_input_and_validates_reply_fields(self):
        user_id = self.database.execute(
            "INSERT INTO users (id, provider_user_id) VALUES (%s, 'turn-owner') RETURNING id",
            (uuid4(),),
        ).fetchone()[0]
        session_id = self.database.execute(
            "INSERT INTO sessions (user_id) VALUES (%s) RETURNING id", (user_id,)
        ).fetchone()[0]
        insert_turn = "INSERT INTO chat_turns (session_id, user_message) VALUES (%s, %s)"
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.database.execute(insert_turn, (session_id, " \t\n"))
        turn_id = self.database.execute(
            insert_turn + " RETURNING id", (session_id, " Hallo! ")
        ).fetchone()[0]

        for update in (
            "user_message = 'Edited'",
            "response = 'Hallo!'",
            "response_created_at = now()",
            "response = chr(9), response_created_at = now()",
        ):
            with self.subTest(update=update), self.assertRaises(psycopg.errors.CheckViolation):
                self.database.execute(f"UPDATE chat_turns SET {update} WHERE id = %s", (turn_id,))

        saved = self.database.execute(
            """
            UPDATE chat_turns SET response = 'Guten Tag!', response_created_at = now()
            WHERE id = %s RETURNING user_message, response
            """,
            (turn_id,),
        ).fetchone()
        self.assertEqual(saved, (" Hallo! ", "Guten Tag!"))
        self.database.execute("DELETE FROM sessions WHERE id = %s", (session_id,))
        self.assertIsNone(self.database.execute(
            "SELECT id FROM chat_turns WHERE id = %s", (turn_id,)
        ).fetchone())


class SessionTests(PostgresApiTestCase):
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


class ReviewTests(PostgresApiTestCase):
    def setUp(self):
        super().setUp()
        self.payload = {"request_id": str(uuid4()), "text": "Ich gehen."}
        self.correction = Correction(
            original="gehen", corrected="gehe", explanation="Use first person singular.",
            category="grammar:conjugation",
        )
        self.metadata = GenerationMetadata(
            provider="test", model="reviewer", latency_ms=12, input_tokens=7, output_tokens=11,
        )
        self.invoke = Mock(return_value=KernelResult(
            ReviewerContent(corrections=[self.correction]), self.metadata,
        ))
        reviewer = Mock(spec=Kernel, provider="test", model_name="reviewer", invoke=self.invoke)
        tutor = TutorService(Mock(spec=Kernel), reviewer, Session(), getLogger(__name__))
        factory = patch("src.core.dependencies.make_review_tutor", return_value=tutor)
        self.factory = factory.start()
        self.addCleanup(factory.stop)
        self.client = TestClient(app, headers=signed_headers())
        self.addCleanup(self.client.close)

    def test_persists_corrections_and_replays_without_generation(self):
        response = self.client.post("/review", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"corrections": [self.correction.model_dump(mode="json")]})
        messages, = self.invoke.call_args.args
        self.assertEqual([message for message in messages if message[0] == "user"],
                         [("user", self.payload["text"])])
        with TestClient(app, headers=signed_headers(sid="sess_other")) as client:
            response = client.post("/review", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"corrections": [self.correction.model_dump(mode="json")]})
        self.factory.assert_called_once()
        self.assertEqual(self.database.execute(
            "SELECT original, corrected, explanation, category FROM corrections"
        ).fetchall(), [(
            self.correction.original, self.correction.corrected,
            self.correction.explanation, self.correction.category.value,
        )])
        self.assertEqual(self.database.execute(
            "SELECT outcome, provider, model, latency_ms, input_tokens, output_tokens "
            "FROM review_attempts"
        ).fetchall(), [("succeeded", "test", "reviewer", 12, 7, 11)])

    def test_empty_replay_conflict_and_ownership(self):
        self.invoke.return_value = KernelResult(ReviewerContent(corrections=[]), self.metadata)
        self.assertEqual(self.client.post("/review", json=self.payload).json(), {"corrections": []})
        self.assertEqual(self.client.post("/review", json=self.payload).json(), {"corrections": []})
        other_text = {**self.payload, "text": "Guten Morgen."}
        self.assertEqual(self.client.post("/review", json=other_text).status_code, 409)
        self.invoke.assert_called_once()
        self.assertEqual(self.client.post(
            "/review", json=other_text, headers=signed_headers("user_other"),
        ).status_code, 200)
        self.assertEqual(self.invoke.call_count, 2)

    def test_failures_persist_attempts_and_allow_retry_with_same_text(self):
        invalid_correction = self.correction.model_copy(update={"original": "absent"})
        self.invoke.side_effect = [
            TimeoutError(),
            KernelResult(ReviewerContent(corrections=[invalid_correction]), self.metadata),
            self.invoke.return_value,
        ]
        self.assertEqual(self.client.post("/review", json=self.payload).status_code, 502)
        self.assertEqual(self.client.post("/review", json=self.payload).status_code, 502)
        self.assertEqual(self.database.execute(
            "SELECT count(*) FROM corrections"
        ).fetchone(), (0,))
        self.assertEqual(self.client.post("/review", json=self.payload).status_code, 200)
        self.assertCountEqual(self.database.execute(
            "SELECT outcome, input_tokens FROM review_attempts"
        ).fetchall(), [("failed", None), ("failed", 7), ("succeeded", 7)])

    def test_validates_body_and_requires_authentication(self):
        self.assertEqual(self.client.post("/review", json={**self.payload, "text": " "}).status_code, 422)
        self.assertEqual(self.client.post("/review", json={"text": "Hallo"}).status_code, 422)
        with TestClient(app) as client:
            self.assertEqual(client.post("/review", json=self.payload).status_code, 401)
        self.factory.assert_not_called()

    def test_overlapping_retries_generate_only_once(self):
        started = Event()
        release = Event()

        def generate(messages):
            started.set()
            if not release.wait(5):
                raise TimeoutError("Test did not release review generation")
            return self.invoke.return_value

        def submit():
            with TestClient(app, headers=signed_headers()) as client:
                return client.post("/review", json=self.payload)

        self.invoke.side_effect = generate
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(submit)
            try:
                self.assertTrue(started.wait(5))
                second = executor.submit(submit)
            finally:
                release.set()
            self.assertEqual(first.result().status_code, 200)
            self.assertEqual(second.result().json(), first.result().json())
        self.invoke.assert_called_once()


class ChatTests(PostgresApiTestCase):
    def setUp(self):
        super().setUp()
        self.client = TestClient(app, headers=signed_headers())
        self.addCleanup(self.client.close)
        session = self.client.post("/sessions").json()
        self.session_id = session["id"]
        self.session_path = f"/sessions/{self.session_id}"
        self.initial_activity = session["last_activity_at"]
        self.correction = Correction(
            original="gehen", corrected="gehe", explanation="Use first person singular.",
            category="grammar:conjugation",
        )
        self.reply = Mock(spec=Kernel, provider="test", model_name="reply-model")
        self.review = Mock(spec=Kernel, provider="test", model_name="review-model")
        self.reply.invoke.return_value = KernelResult(
            ChatbotContent(reply="Wohin gehst du?"),
            GenerationMetadata(provider="test", model="reply-model", latency_ms=3, input_tokens=12),
        )
        self.review.invoke.return_value = KernelResult(
            ReviewerContent(corrections=[self.correction]),
            GenerationMetadata(provider="test", model="review-model", latency_ms=5, input_tokens=8),
        )
        tutor = TutorService(self.reply, self.review, Session(), getLogger(__name__))
        factory = patch("src.core.dependencies.make_review_tutor", return_value=tutor)
        self.factory = factory.start()
        self.addCleanup(factory.stop)

    def submit(self, text="Ich gehen.", **kwargs):
        return self.client.post("/chat", json={"session_id": self.session_id, "text": text}, **kwargs)

    def test_runs_both_generations_concurrently_and_reopens_ordered_feedback(self):
        reply_started, review_started = Event(), Event()

        def generate_reply(messages):
            reply_started.set()
            self.assertTrue(review_started.wait(3))
            return self.reply.invoke.return_value

        def generate_review(messages):
            review_started.set()
            self.assertTrue(reply_started.wait(3))
            return self.review.invoke.return_value

        self.reply.invoke.side_effect = generate_reply
        self.review.invoke.side_effect = generate_review
        response = self.submit()
        self.assertEqual(response.status_code, 200)
        turn = response.json()
        self.assertEqual(turn["user_message"]["review"], {
            "status": "succeeded", "corrections": [self.correction.model_dump(mode="json")],
        })
        self.assertNotIn("review", turn["assistant_message"])
        self.review.invoke.return_value = KernelResult(
            ReviewerContent(corrections=[]), self.review.invoke.return_value.metadata,
        )
        second = self.submit("Nach Hause.")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.reply.invoke.call_args.args[0][1:], [
            ("user", "Ich gehen."), ("assistant", "Wohin gehst du?"), ("user", "Nach Hause."),
        ])
        self.assertEqual(self.review.invoke.call_args.args[0][1:], [("user", "Nach Hause.")])
        reopened = self.client.get(self.session_path).json()
        self.assertEqual(reopened["transcript"], [*turn.values(), *second.json().values()])
        self.assertGreater(reopened["last_activity_at"], self.initial_activity)
        self.assertCountEqual(self.database.execute(
            "SELECT task, model, input_tokens FROM chat_generation_attempts"
        ).fetchall(), [("reply", "reply-model", 12), ("review", "review-model", 8)] * 2)

    def test_ownership_check_precedes_generation(self):
        response = self.submit(headers=signed_headers("user_another"))
        self.assertEqual(response.status_code, 404)
        self.factory.assert_not_called()
        self.assertEqual(self.client.get(self.session_path).json()["transcript"], [])

    def test_failed_review_saves_the_reply_and_explicit_error(self):
        self.review.invoke.side_effect = TimeoutError()
        response = self.submit()
        self.assertEqual(response.status_code, 200)
        transcript = self.client.get(self.session_path).json()["transcript"]
        self.assertEqual(transcript[0]["review"], {
            "status": "failed", "error": "review_generation_failed", "corrections": [],
        })
        self.assertEqual(transcript[1]["text"], "Wohin gehst du?")
        self.assertCountEqual(self.database.execute(
            "SELECT task, outcome FROM chat_generation_attempts"
        ).fetchall(), [("reply", "succeeded"), ("review", "failed")])

    def test_failed_reply_records_both_attempts_and_keeps_transcript_unchanged(self):
        self.reply.invoke.side_effect = TimeoutError()
        self.assertEqual(self.submit().status_code, 502)
        self.review.invoke.assert_called_once()
        session = self.client.get(self.session_path).json()
        self.assertEqual(session["transcript"], [])
        self.assertEqual(session["last_activity_at"], self.initial_activity)
        self.assertEqual(self.database.execute("SELECT count(*) FROM corrections").fetchone(), (0,))
        self.assertCountEqual(self.database.execute(
            "SELECT task, outcome, user_message_id FROM chat_generation_attempts"
        ).fetchall(), [("reply", "failed", None), ("review", "succeeded", None)])

    def test_storage_failure_rolls_back_the_whole_turn(self):
        self.database.execute(
            "ALTER TABLE chat_generation_attempts ADD CHECK (model <> 'review-model')"
        )
        with TestClient(app, headers=signed_headers(), raise_server_exceptions=False) as client:
            response = client.post("/chat", json={"session_id": self.session_id, "text": "Ich gehen."})
        self.assertEqual(response.status_code, 500)
        session = self.client.get(self.session_path).json()
        self.assertEqual(session["transcript"], [])
        self.assertEqual(session["last_activity_at"], self.initial_activity)
        self.assertEqual(self.database.execute("SELECT count(*) FROM corrections").fetchone(), (0,))
        self.assertEqual(self.database.execute("SELECT count(*) FROM chat_generation_attempts").fetchone(), (0,))

    def test_correction_survives_deletion_of_the_source_message(self):
        response = self.submit()
        self.assertEqual(response.status_code, 200)
        source_id = response.json()["user_message"]["id"]
        self.database.execute("DELETE FROM session_messages WHERE id = %s", (source_id,))
        self.assertEqual(self.database.execute(
            "SELECT source_message_id, original FROM corrections"
        ).fetchall(), [(None, self.correction.original)])


class ChatMigrationTests(PostgresApiTestCase):
    migrations_through = "003"

    def test_existing_messages_and_standalone_corrections_survive_upgrade(self):
        user_id, request_id = uuid4(), uuid4()
        self.database.execute(
            "INSERT INTO users (id, provider_user_id) VALUES (%s, 'user_owner')", (user_id,),
        )
        session_id = self.database.execute(
            "INSERT INTO sessions (user_id) VALUES (%s) RETURNING id", (user_id,),
        ).fetchone()[0]
        self.database.execute(
            "INSERT INTO session_messages (session_id, position, role, text) "
            "VALUES (%s, 0, 'assistant', 'Hallo!')", (session_id,),
        )
        self.database.execute(
            "INSERT INTO reviews (user_id, request_id, submitted_text, completed) "
            "VALUES (%s, %s, 'Ich gehen.', true)", (user_id, request_id),
        )
        self.database.execute(
            "INSERT INTO corrections "
            "(user_id, request_id, position, original, corrected, explanation, category) "
            "VALUES (%s, %s, 0, 'gehen', 'gehe', 'Use first person singular.', 'grammar:conjugation')",
            (user_id, request_id),
        )

        migration = Path(__file__).resolve().parents[1] / "migrations" / "004_chat_turns.sql"
        self.database.execute(migration.read_bytes())
        with TestClient(app, headers=signed_headers()) as client:
            transcript = client.get(f"/sessions/{session_id}").json()["transcript"]
            self.assertEqual(transcript[0]["text"], "Hallo!")
            self.assertNotIn("review", transcript[0])
            review = client.post("/review", json={"request_id": str(request_id), "text": "Ich gehen."})
            self.assertEqual(review.status_code, 200)
            self.assertEqual(review.json()["corrections"][0]["corrected"], "gehe")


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
