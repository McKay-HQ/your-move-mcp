"""Refuse oversized HTTP requests before they are read into memory."""

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RequestSizeLimit:
    """Wrap an ASGI app and answer 413 to any request body larger than max_bytes.

    The MCP SDK reads the whole body into memory before parsing it, so without a limit one large request could use up the
    server's memory. A declared Content-Length is checked first. Otherwise the body is read here, at most max_bytes of it,
    and handed to the app only once it is known to fit.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self._app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        if self._declared_length(scope) > self._max_bytes:
            await self._refuse(send)
            return
        body = await self._read_body(receive)
        if body is None:
            await self._refuse(send)
            return
        await self._app(scope, self._replaying(body, receive), send)

    async def _read_body(self, receive: Receive) -> bytes | None:
        """Read the whole body, or return None as soon as it grows past the limit."""
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                break
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > self._max_bytes:
                return None
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        return b"".join(chunks)

    @staticmethod
    def _replaying(body: bytes, receive: Receive) -> Receive:
        """Give the app the body already read as one message, then pass on whatever the client sends next."""
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}

        return replay

    @staticmethod
    def _declared_length(scope: Scope) -> int:
        for name, value in scope["headers"]:
            if name == b"content-length":
                return int(value) if value.isdigit() else 0
        return 0

    @staticmethod
    async def _refuse(send: Send) -> None:
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"text/plain")]})
        await send({"type": "http.response.body", "body": b"Request body too large."})
