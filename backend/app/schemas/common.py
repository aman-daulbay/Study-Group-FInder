from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, PlainSerializer

# ISO 8601 UTC with "Z", as in the contract examples.
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda d: d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"), return_type=str),
]


def _no_nul(value: str) -> str:
    # PostgreSQL text cannot store NUL; reject at the boundary (422) instead of a DB error (500).
    if "\x00" in value:
        raise ValueError("Text must not contain NUL characters")
    return value


NoNul = AfterValidator(_no_nul)
