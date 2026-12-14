"""The one error shape the web app understands (docs/api.md)."""

import secrets
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

STATUS = {
    "bad_request": 400,
    "not_found": 404,
    "pack_unavailable": 400,
    "llm_unavailable": 503,
    "engine_unavailable": 503,
    "unknown": 500,
}


def now() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


class ApiFailure(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    @property
    def status(self) -> int:
        return STATUS[self.code]

    def body(self) -> dict:
        ref = f"req_{secrets.token_hex(3)}"
        return {"error": {"code": self.code, "message": self.message, "ref": ref, "at": now()}}
