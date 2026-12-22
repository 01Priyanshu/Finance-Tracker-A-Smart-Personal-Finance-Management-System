import pytest
from fastapi.testclient import TestClient

from finance_v2.load_benchmark import (
    latency_metrics,
    summarize,
)
from finance_v2.server import (
    create_protected_app,
)


@pytest.fixture
def client(tmp_path):

    app = create_protected_app(
        data_dir=tmp_path,
        report_dir=tmp_path,
        max_body_bytes=1024,
    )

    with TestClient(
        app,
        base_url="http://localhost",
    ) as test_client:

        yield test_client


def test_request_id(client):

    response = client.get("/")

    assert response.status_code == 200

    assert response.headers.get(
        "x-request-id"
    )


def test_unique_request_ids(client):

    first = client.get("/")

    second = client.get("/")

    assert first.headers[
        "x-request-id"
    ] != second.headers[
        "x-request-id"
    ]


def test_security_headers(client):

    response = client.get("/")

    assert response.headers[
        "x-content-type-options"
    ] == "nosniff"

    assert response.headers[
        "x-frame-options"
    ] == "DENY"

    assert response.headers[
        "referrer-policy"
    ] == "no-referrer"

    assert response.headers[
        "cache-control"
    ] == "no-store"


def test_oversized_body(client):

    response = client.post(
        "/api/classify",
        json={
            "description": "a" * 3000,
            "amount_cents": -5000,
        },
    )

    assert response.status_code == 413


def test_normal_request_body(client):

    response = client.post(
        "/api/classify",
        json={
            "description": "electricity bill",
            "amount_cents": -5000,
        },
    )

    # Temporary fixture has no ML artifact.
    # 503 confirms the request passed middleware.
    assert response.status_code == 503


def test_untrusted_host(client):

    response = client.get(
        "/",
        headers={
            "Host": "untrusted.example"
        },
    )

    assert response.status_code == 400


def test_error_response_headers(client):

    response = client.get(
        "/nonexistent"
    )

    assert response.status_code == 404

    assert response.headers[
        "x-content-type-options"
    ] == "nosniff"


def test_latency_statistics():

    metrics = latency_metrics(
        [10, 20, 30, 40, 50]
    )

    assert metrics[
        "median_ms"
    ] == 30

    assert metrics[
        "p95_ms"
    ] == 48


def test_empty_latency_statistics():

    metrics = latency_metrics([])

    assert metrics[
        "median_ms"
    ] is None


def test_load_result_summary():

    results = [
        {
            "endpoint": "/api/overview",
            "status": "200",
            "success": True,
            "latency_ms": 20,
        },
        {
            "endpoint": "/api/overview",
            "status": "503",
            "success": False,
            "latency_ms": 100,
        },
    ]

    report = summarize(
        results,
        elapsed=1.0,
    )

    assert report["total_requests"] == 2

    assert report["successful_requests"] == 1

    assert report["failed_requests"] == 1

    assert report["success_rate_pct"] == 50.0

    assert report[
        "requests_per_second"
    ] == 2.0