from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer

# ISO 8601 UTC with "Z", as in the contract examples.
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda d: d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"), return_type=str),
]
