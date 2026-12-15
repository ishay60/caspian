"""User repository — abstract interface + JSON file implementation."""

from __future__ import annotations

import json
import unicodedata
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path

from caspian.db.ids import safe_id

from caspian.auth.models import UserDocument


def normalize_email(email: str) -> str:
    """The form an email is stored and compared in: no spaces around it, any case."""
    return unicodedata.normalize("NFKC", email).strip().casefold()


class UserRepository(ABC):
    """Abstract base for user persistence."""

    @abstractmethod
    async def get(self, user_id: str) -> UserDocument | None:
        ...

    @abstractmethod
    async def get_by_email(self, email: str) -> UserDocument | None:
        ...

    @abstractmethod
    async def save(self, user: UserDocument) -> UserDocument:
        ...

    @abstractmethod
    async def delete(self, user_id: str) -> bool:
        ...

    def generate_id(self) -> str:
        return uuid.uuid4().hex[:12]


class JsonFileUserRepository(UserRepository):
    """Store users as JSON files on disk.

    Directory layout:
        {base_dir}/{user_id}.json

    Thread-safety: uses atomic write (write to temp + rename).
    """

    def __init__(self, base_dir: str | Path | None = None):
        if base_dir is None:
            base_dir = Path(".data") / "users"
        self.base_dir = Path(base_dir)

    def _user_path(self, user_id: str) -> Path:
        return self.base_dir / f"{safe_id(user_id)}.json"

    async def get(self, user_id: str) -> UserDocument | None:
        path = self._user_path(user_id)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return UserDocument(**data)
        except (json.JSONDecodeError, Exception):
            return None

    async def get_by_email(self, email: str) -> UserDocument | None:
        """Scan all user files to find one by email.

        Acceptable for JSON MVP; replace with indexed lookup for production.

        Emails compare as normalize_email makes them. Before 15 Dec 2026 sign-up
        stored " A@x.com" as "a@x.com" but checked for it as " a@x.com", so a
        second account could take someone's email and their sign-in found
        whichever file came first. If an email has two accounts, the first one
        made is the one that signs in.
        """
        if not self.base_dir.exists():
            return None
        wanted = normalize_email(email)
        found: list[UserDocument] = []
        for path in self.base_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if normalize_email(data.get("email", "")) == wanted:
                    found.append(UserDocument(**data))
            except (json.JSONDecodeError, Exception):
                continue
        return min(found, key=lambda u: (u.created_at, u.id)) if found else None

    async def save(self, user: UserDocument) -> UserDocument:
        # Assign ID if missing
        if not user.id:
            user = user.model_copy(update={"id": self.generate_id()})

        # Update timestamp
        now = datetime.now(timezone.utc).isoformat()
        user = user.model_copy(update={"updated_at": now})

        # Ensure directory exists
        self.base_dir.mkdir(parents=True, exist_ok=True)

        # Atomic write
        path = self._user_path(user.id)
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(
            user.model_dump_json(indent=2),
            encoding="utf-8",
        )
        tmp_path.rename(path)
        return user

    async def delete(self, user_id: str) -> bool:
        path = self._user_path(user_id)
        if path.exists():
            path.unlink()
            return True
        return False
