"""Refuses very large requests, so nobody can fill the server's memory."""

from fastapi import HTTPException

MAX_BYTES = 2_000_000


class LimitBodySize:
    """Runs around every request and counts the bytes as they arrive.

    It counts instead of trusting the Content-Length header, which a sender can
    leave out.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        received = 0

        async def counting_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BYTES:
                raise HTTPException(413, "This request is too large")
            return message

        await self.app(scope, counting_receive, send)
