"""Ids that become file names on the Fly volume.

Song and user ids are joined into paths (.data/songs/<user>/<song>.json). An id
from a URL or a token must never climb out of that folder ("../users/x"), even
with a forged token, so only plain ids are accepted: today's are 12 hex digits
(uuid4().hex[:12]), and older ones like "local" are letters too.
"""

import re

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class BadIdError(ValueError):
    pass


def safe_id(value: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise BadIdError("Not a valid id")
    return value
