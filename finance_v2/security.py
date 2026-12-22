import asyncio
from uuid import uuid4

from starlette.responses import JSONResponse


class APIProtectionMiddleware:
    """Bound request bodies and concurrent API processing."""

    def __init__(
        self,
        app,
        max_body_bytes: int = 16384,
        max_concurrent_requests: int = 32,
        queue_timeout: float = 10.0,
    ):

        if max_body_bytes < 1:
            raise ValueError(
                "Body limit must be positive."
            )

        if max_concurrent_requests < 1:
            raise ValueError(
                "Concurrency limit must be positive."
            )

        if queue_timeout <= 0:
            raise ValueError(
                "Queue timeout must be positive."
            )

        self.app = app
        self.max_body_bytes = max_body_bytes
        self.queue_timeout = queue_timeout

        self.semaphore = asyncio.Semaphore(
            max_concurrent_requests
        )

    async def __call__(
        self,
        scope,
        receive,
        send,
    ):

        if scope["type"] != "http":
            await self.app(
                scope,
                receive,
                send,
            )
            return

        request_id = uuid4().hex

        async def protected_send(message):

            if (
                message["type"]
                == "http.response.start"
            ):

                headers = list(
                    message.get("headers", [])
                )

                headers.extend(
                    [
                        (
                            b"x-request-id",
                            request_id.encode(),
                        ),
                        (
                            b"x-content-type-options",
                            b"nosniff",
                        ),
                        (
                            b"x-frame-options",
                            b"DENY",
                        ),
                        (
                            b"referrer-policy",
                            b"no-referrer",
                        ),
                        (
                            b"cache-control",
                            b"no-store",
                        ),
                    ]
                )

                message = {
                    **message,
                    "headers": headers,
                }

            await send(message)

        async def reject(
            status: int,
            detail: str,
        ):

            response = JSONResponse(
                {
                    "detail": detail,
                    "request_id": request_id,
                },
                status_code=status,
            )

            await response(
                scope,
                receive,
                protected_send,
            )

        headers = dict(
            scope.get("headers", [])
        )

        content_length = headers.get(
            b"content-length"
        )

        if content_length is not None:

            try:
                length = int(content_length)

            except ValueError:

                await reject(
                    400,
                    "Invalid Content-Length.",
                )

                return

            if length < 0:

                await reject(
                    400,
                    "Invalid Content-Length.",
                )

                return

            if length > self.max_body_bytes:

                await reject(
                    413,
                    "Request body too large.",
                )

                return

        try:

            await asyncio.wait_for(
                self.semaphore.acquire(),
                timeout=self.queue_timeout,
            )

        except TimeoutError:

            await reject(
                503,
                "Server busy. Please retry.",
            )

            return

        try:

            method = scope.get(
                "method",
                "GET",
            )

            if method in {
                "POST",
                "PUT",
                "PATCH",
            }:

                chunks = []
                total = 0

                while True:

                    message = await receive()

                    if message["type"] == "http.disconnect":
                        return

                    body = message.get(
                        "body",
                        b"",
                    )

                    total += len(body)

                    if total > self.max_body_bytes:

                        await reject(
                            413,
                            "Request body too large.",
                        )

                        return

                    chunks.append(body)

                    if not message.get(
                        "more_body",
                        False,
                    ):
                        break

                delivered = False

                async def replay_receive():

                    nonlocal delivered

                    if not delivered:

                        delivered = True

                        return {
                            "type": "http.request",
                            "body": b"".join(chunks),
                            "more_body": False,
                        }

                    return await receive()

                await self.app(
                    scope,
                    replay_receive,
                    protected_send,
                )

            else:

                await self.app(
                    scope,
                    receive,
                    protected_send,
                )

        finally:

            self.semaphore.release()