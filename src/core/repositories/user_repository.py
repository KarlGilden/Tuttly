from typing import Protocol
from uuid import UUID


class UserRepository(Protocol):
    def resolve_provider_user(self, provider_user_id: str) -> UUID: ...
