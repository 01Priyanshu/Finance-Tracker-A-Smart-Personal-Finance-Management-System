from pathlib import Path

from starlette.middleware.trustedhost import (
    TrustedHostMiddleware,
)

from finance_v2.api import create_app
from finance_v2.security import APIProtectionMiddleware


def create_protected_app(
    data_dir: str | Path = "data/finance_v2",
    report_dir: str | Path = "reports/finance_v2",
    max_body_bytes: int = 16384,
    max_concurrent_requests: int = 32,
    queue_timeout: float = 10.0,
):

    app = create_app(
        data_dir=data_dir,
        report_dir=report_dir,
    )

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[
            "localhost",
            "127.0.0.1",
        ],
    )

    app.add_middleware(
        APIProtectionMiddleware,
        max_body_bytes=max_body_bytes,
        max_concurrent_requests=(
            max_concurrent_requests
        ),
        queue_timeout=queue_timeout,
    )

    return app


app = create_protected_app()