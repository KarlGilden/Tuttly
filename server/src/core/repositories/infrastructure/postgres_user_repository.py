from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import DictRow

from ..user_repository import UserRepository


class PostgresUserRepository(UserRepository):
    def __init__(self, connection: Connection[DictRow]) -> None:
        self.connection = connection

    def resolve_provider_user(self, provider_user_id: str) -> UUID:
        with self.connection.transaction():
            row = self.connection.execute(
                "SELECT id FROM users WHERE provider_user_id = %s",
                (provider_user_id,),
            ).fetchone()
            if row is None:
                row = self.connection.execute(
                    """
                    INSERT INTO users (id, provider_user_id)
                    VALUES (%s, %s)
                    ON CONFLICT (provider_user_id) DO UPDATE
                        SET provider_user_id = EXCLUDED.provider_user_id
                    RETURNING id
                    """,
                    (uuid4(), provider_user_id),
                ).fetchone()
            if row is None:
                raise RuntimeError("Could not resolve authenticated user")
            return UUID(str(row["id"]))
