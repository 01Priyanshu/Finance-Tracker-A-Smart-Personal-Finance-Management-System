import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from finance_v2.api import create_app
from finance_v2.ledger import generate_transactions
from finance_v2.warehouse import FinancialWarehouse


@pytest.fixture
def api_client(tmp_path):

    data_dir = tmp_path / "data"

    report_dir = tmp_path / "reports"

    data_dir.mkdir()
    report_dir.mkdir()

    ledger = generate_transactions(
        rows=1000,
        accounts=100,
    )

    parquet = (
        data_dir
        / "transactions.parquet"
    )

    ledger.to_parquet(
        parquet,
        index=False,
    )

    warehouse = FinancialWarehouse(
        str(
            data_dir
            / "warehouse.duckdb"
        )
    )

    try:
        warehouse.load_parquet(parquet)

    finally:
        warehouse.close()

    (
        report_dir
        / "benchmark_1000000.json"
    ).write_text(
        json.dumps(
            {"source_rows": 1000}
        ),
        encoding="utf-8",
    )

    reconciliation = pd.DataFrame(
        {
            "account_id": [1, 2],
            "expected_count": [10, 10],
            "actual_count": [9, 10],
            "count_difference": [-1, 0],
            "expected_amount_cents": [
                10000,
                10000,
            ],
            "actual_amount_cents": [
                9000,
                10000,
            ],
            "amount_difference_cents": [
                -1000,
                0,
            ],
            "reconciled": [False, True],
        }
    )

    reconciliation.to_parquet(
        data_dir / "reconciliation.parquet",
        index=False,
    )

    app = create_app(
        data_dir,
        report_dir,
    )

    with TestClient(app) as client:

        yield client


def test_root(api_client):

    response = api_client.get("/")

    assert response.status_code == 200

    assert response.json()[
        "developer"
    ] == "Priyanshu Patra"


def test_health(api_client):

    response = api_client.get(
        "/api/health"
    )

    assert response.status_code == 200

    assert response.json()[
        "status"
    ] == "ready"


def test_overview(api_client):

    response = api_client.get(
        "/api/overview"
    )

    assert response.status_code == 200

    assert response.json()[
        "total_transactions"
    ] == 1000


def test_financial_identity(api_client):

    result = api_client.get(
        "/api/overview"
    ).json()

    assert result["net_cents"] == (
        result["income_cents"]
        - result["expense_cents"]
    )


def test_cash_flow(api_client):

    response = api_client.get(
        "/api/cash-flow"
    )

    assert response.status_code == 200

    assert len(response.json()) > 0


def test_categories(api_client):

    response = api_client.get(
        "/api/categories"
    )

    assert response.status_code == 200

    assert all(
        row["expense_cents"] > 0
        for row in response.json()
    )


def test_transaction_pagination(api_client):

    response = api_client.get(
        "/api/transactions?limit=10"
    )

    result = response.json()

    assert len(result["items"]) == 10

    assert result["has_more"]


def test_transaction_offset(api_client):

    first = api_client.get(
        "/api/transactions?limit=10"
    ).json()["items"]

    second = api_client.get(
        "/api/transactions?limit=10&offset=10"
    ).json()["items"]

    assert {
        row["transaction_id"]
        for row in first
    }.isdisjoint(
        {
            row["transaction_id"]
            for row in second
        }
    )


def test_category_filter(api_client):

    result = api_client.get(
        "/api/transactions",
        params={
            "category": "Groceries"
        },
    ).json()

    assert len(result["items"]) > 0

    assert all(
        row["category"] == "Groceries"
        for row in result["items"]
    )


def test_direction_filter(api_client):

    result = api_client.get(
        "/api/transactions",
        params={
            "transaction_type": "debit"
        },
    ).json()

    assert all(
        row["amount_cents"] < 0
        for row in result["items"]
    )


def test_pagination_limit(api_client):

    response = api_client.get(
        "/api/transactions?limit=10000"
    )

    assert response.status_code == 422


def test_invalid_date_range(api_client):

    response = api_client.get(
        "/api/transactions",
        params={
            "start_date": "2025-12-01",
            "end_date": "2025-01-01",
        },
    )

    assert response.status_code == 422


def test_sql_injection_input(api_client):

    response = api_client.get(
        "/api/transactions",
        params={
            "category": "' OR 1=1 --"
        },
    )

    assert response.status_code == 200

    assert response.json()[
        "items"
    ] == []


def test_csv_export(api_client):

    response = api_client.get(
        "/api/transactions/export?limit=5"
    )

    assert response.status_code == 200

    assert response.headers[
        "content-type"
    ].startswith("text/csv")

    assert len(
        response.text.splitlines()
    ) == 6


def test_reconciliation(api_client):

    response = api_client.get(
        "/api/reconciliation"
    )

    assert response.status_code == 200

    assert len(response.json()) == 1

    assert response.json()[0][
        "reconciled"
    ] is False


def test_report_access(api_client):

    response = api_client.get(
        "/api/reports/etl"
    )

    assert response.status_code == 200

    assert response.json()[
        "source_rows"
    ] == 1000


def test_unknown_report(api_client):

    response = api_client.get(
        "/api/reports/unknown"
    )

    assert response.status_code == 404


def test_missing_report(api_client):

    response = api_client.get(
        "/api/reports/classification"
    )

    assert response.status_code == 503


def test_missing_anomaly_artifact(api_client):

    response = api_client.get(
        "/api/anomalies"
    )

    assert response.status_code == 503


def test_missing_classifier(api_client):

    response = api_client.post(
        "/api/classify",
        json={
            "description": "Grocery payment",
            "amount_cents": -2500,
        },
    )

    assert response.status_code == 503


def test_invalid_classification_amount(
    api_client,
):

    response = api_client.post(
        "/api/classify",
        json={
            "description": "Grocery payment",
            "amount_cents": 0,
        },
    )

    assert response.status_code == 422