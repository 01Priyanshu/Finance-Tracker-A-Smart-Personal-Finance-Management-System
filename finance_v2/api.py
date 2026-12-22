import csv
import io
import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import duckdb
import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

REPORT_FILES = {
    "etl": "benchmark_1000000.json",
    "queries": "query_benchmark.json",
    "postgres": "postgres_load.json",
    "classification": "ml_benchmark.json",
    "anomalies": "anomaly_benchmark.json",
    "planning": "planning_benchmark.json",
}


TRANSACTION_COLUMNS = [
    "transaction_id",
    "account_id",
    "posted_at",
    "amount_cents",
    "currency",
    "transaction_type",
    "category",
    "merchant",
]


class ClassificationRequest(BaseModel):

    description: str = Field(
        min_length=3,
        max_length=500,
    )

    amount_cents: int = Field(
        strict=True,
        ge=-100_000_000,
        le=100_000_000,
    )


def create_app(
    data_dir: str | Path = "data/finance_v2",
    report_dir: str | Path = "reports/finance_v2",
) -> FastAPI:

    data_path = Path(data_dir).resolve()

    report_path = Path(report_dir).resolve()

    database = data_path / "warehouse.duckdb"

    app = FastAPI(
        title="LedgerLens Financial Intelligence API",
        version="2.0.0",
        description=(
            "Financial analytics, transaction monitoring, "
            "reconciliation and predictive intelligence. "
            "Developed by Priyanshu Patra. "
            "Synthetic demonstration data only."
        ),
    )

    def require_file(path: Path):

        if not path.is_file():

            raise HTTPException(
                status_code=503,
                detail=(
                    f"Required artifact unavailable: "
                    f"{path.name}"
                ),
            )

    def query(
        sql: str,
        parameters=None,
    ) -> list[dict]:

        require_file(database)

        with duckdb.connect(
            str(database),
            read_only=True,
            config={"threads": 2},
        ) as connection:

            result = connection.execute(
                sql,
                parameters or [],
            )

            columns = [
                column[0]
                for column in result.description
            ]

            return [
                dict(zip(columns, row))
                for row in result.fetchall()
            ]

    def transaction_filters(
        category,
        account_id,
        transaction_type,
        search,
        start_date,
        end_date,
    ):

        conditions = []

        parameters = []

        if (
            start_date
            and end_date
            and start_date > end_date
        ):

            raise HTTPException(
                status_code=422,
                detail="Invalid date range.",
            )

        if category:

            conditions.append(
                "category = ?"
            )

            parameters.append(category)

        if account_id is not None:

            conditions.append(
                "account_id = ?"
            )

            parameters.append(account_id)

        if transaction_type:

            conditions.append(
                "transaction_type = ?"
            )

            parameters.append(
                transaction_type
            )

        if search:

            conditions.append(
                """
                strpos(
                    lower(merchant),
                    lower(?)
                ) > 0
                """
            )

            parameters.append(search)

        if start_date:

            conditions.append(
                "posted_at >= CAST(? AS DATE)"
            )

            parameters.append(start_date)

        if end_date:

            conditions.append(
                """
                posted_at <
                CAST(? AS DATE) + INTERVAL 1 DAY
                """
            )

            parameters.append(end_date)

        where = (
            "WHERE "
            + " AND ".join(conditions)
            if conditions
            else ""
        )

        return where, parameters

    def read_report(name: str):

        if name not in REPORT_FILES:

            raise HTTPException(
                status_code=404,
                detail="Unknown report.",
            )

        path = (
            report_path
            / REPORT_FILES[name]
        )

        require_file(path)

        return json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

    @app.get("/")
    def root():

        return {
            "name": "LedgerLens",
            "version": "2.0.0",
            "developer": "Priyanshu Patra",
            "documentation": "/docs",
            "dataset_type": "Synthetic",
        }

    @app.get("/api/health")
    def health():

        query(
            "SELECT 1 FROM transactions LIMIT 1"
        )

        reports = {
            name: (
                report_path / filename
            ).is_file()
            for name, filename
            in REPORT_FILES.items()
        }

        return {
            "status": "ready",
            "warehouse": "available",
            "reports": reports,
            "model_available": (
                data_path
                / "models"
                / "transaction_classifier.joblib"
            ).is_file(),
        }

    @app.get("/api/overview")
    def overview():

        return query(
            """
            SELECT
                COUNT(*) AS total_transactions,
                COUNT(DISTINCT account_id)
                    AS total_accounts,
                CAST(COALESCE(SUM(
                    CASE WHEN amount_cents > 0
                    THEN amount_cents ELSE 0 END
                ), 0) AS BIGINT) AS income_cents,
                CAST(COALESCE(SUM(
                    CASE WHEN amount_cents < 0
                    THEN -amount_cents ELSE 0 END
                ), 0) AS BIGINT) AS expense_cents,
                CAST(COALESCE(SUM(
                    amount_cents
                ), 0) AS BIGINT) AS net_cents,
                MIN(posted_at) AS period_start,
                MAX(posted_at) AS period_end
            FROM transactions
            """
        )[0]

    @app.get("/api/cash-flow")
    def cash_flow():

        return query(
            """
            SELECT
                strftime(
                    posted_at, '%Y-%m'
                ) AS month,
                CAST(SUM(
                    CASE WHEN amount_cents > 0
                    THEN amount_cents ELSE 0 END
                ) AS BIGINT) AS income_cents,
                CAST(SUM(
                    CASE WHEN amount_cents < 0
                    THEN -amount_cents ELSE 0 END
                ) AS BIGINT) AS expense_cents,
                CAST(SUM(amount_cents)
                    AS BIGINT) AS net_cents
            FROM transactions
            GROUP BY month
            ORDER BY month
            """
        )

    @app.get("/api/categories")
    def categories():

        return query(
            """
            SELECT
                category,
                COUNT(*) AS transaction_count,
                CAST(-SUM(amount_cents)
                    AS BIGINT) AS expense_cents
            FROM transactions
            WHERE amount_cents < 0
            GROUP BY category
            ORDER BY expense_cents DESC
            """
        )

    @app.get("/api/transactions")
    def transactions(
        category: str | None = Query(
            None,
            max_length=100,
        ),
        account_id: int | None = Query(
            None,
            ge=1,
        ),
        transaction_type: Literal[
            "credit",
            "debit",
        ] | None = None,
        search: str | None = Query(
            None,
            max_length=100,
        ),
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = Query(
            50,
            ge=1,
            le=100,
        ),
        offset: int = Query(
            0,
            ge=0,
            le=1_000_000,
        ),
    ):

        where, parameters = (
            transaction_filters(
                category,
                account_id,
                transaction_type,
                search,
                start_date,
                end_date,
            )
        )

        rows = query(
            f"""
            SELECT
                transaction_id,
                account_id,
                posted_at,
                amount_cents,
                currency,
                transaction_type,
                category,
                merchant
            FROM transactions
            {where}
            ORDER BY
                posted_at DESC,
                transaction_id DESC
            LIMIT ? OFFSET ?
            """,
            [
                *parameters,
                limit + 1,
                offset,
            ],
        )

        return {
            "items": rows[:limit],
            "limit": limit,
            "offset": offset,
            "has_more": len(rows) > limit,
        }

    @app.get("/api/transactions/export")
    def export_transactions(
        limit: int = Query(
            1000,
            ge=1,
            le=1000,
        ),
        category: str | None = Query(
            None,
            max_length=100,
        ),
    ):

        where, parameters = (
            transaction_filters(
                category,
                None,
                None,
                None,
                None,
                None,
            )
        )

        rows = query(
            f"""
            SELECT *
            FROM transactions
            {where}
            ORDER BY
                posted_at DESC,
                transaction_id DESC
            LIMIT ?
            """,
            [*parameters, limit],
        )

        output = io.StringIO()

        writer = csv.DictWriter(
            output,
            fieldnames=TRANSACTION_COLUMNS,
        )

        writer.writeheader()

        for row in rows:

            for field in (
                "merchant",
                "category",
                "currency",
                "transaction_type",
            ):

                value = str(row[field])

                if value.lstrip().startswith(
                    ("=", "+", "-", "@")
                ):

                    row[field] = "'" + value

            writer.writerow(row)

        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": (
                    "attachment; "
                    "filename=ledgerlens_transactions.csv"
                )
            },
        )

    @app.get("/api/reconciliation")
    def reconciliation(
        limit: int = Query(
            50,
            ge=1,
            le=100,
        ),
        offset: int = Query(
            0,
            ge=0,
        ),
    ):

        path = (
            data_path
            / "reconciliation.parquet"
        )

        require_file(path)

        return query(
            """
            SELECT
                account_id,
                expected_count,
                actual_count,
                count_difference,
                expected_amount_cents,
                actual_amount_cents,
                amount_difference_cents,
                reconciled
            FROM read_parquet(?)
            WHERE reconciled = false
            ORDER BY
                abs(amount_difference_cents) DESC,
                account_id
            LIMIT ? OFFSET ?
            """,
            [
                str(path),
                limit,
                offset,
            ],
        )

    @app.get("/api/anomalies")
    def anomalies(
        limit: int = Query(
            50,
            ge=1,
            le=100,
        ),
        offset: int = Query(
            0,
            ge=0,
        ),
    ):

        path = (
            data_path
            / "anomaly_alerts.parquet"
        )

        require_file(path)

        return query(
            """
            SELECT
                transaction_id,
                account_id,
                posted_at,
                category,
                amount_cents,
                anomaly_score,
                anomaly_reason
            FROM read_parquet(?)
            ORDER BY
                anomaly_score DESC,
                transaction_id
            LIMIT ? OFFSET ?
            """,
            [
                str(path),
                limit,
                offset,
            ],
        )

    @app.get("/api/budgets")
    def budgets(
        status: Literal[
            "over_budget",
            "within_budget",
            "unbudgeted_expense",
        ] | None = None,
        limit: int = Query(
            50,
            ge=1,
            le=100,
        ),
        offset: int = Query(
            0,
            ge=0,
        ),
    ):

        path = (
            data_path
            / "budget_variance.parquet"
        )

        require_file(path)

        where = (
            "WHERE status = ?"
            if status
            else ""
        )

        filters = [status] if status else []

        return query(
            f"""
            SELECT
                account_id,
                category,
                budget_cents,
                actual_cents,
                variance_cents,
                status
            FROM read_parquet(?)
            {where}
            ORDER BY
                variance_cents DESC,
                account_id,
                category
            LIMIT ? OFFSET ?
            """,
            [
                str(path),
                *filters,
                limit,
                offset,
            ],
        )

    @app.get("/api/forecast")
    def forecast():

        path = (
            data_path
            / "forecast_backtest.parquet"
        )

        require_file(path)

        planning = read_report(
            "planning"
        )["forecasting"]

        return {
            "selected_method": (
                planning["selected_method"]
            ),
            "test_metrics": (
                planning["test_metrics"]
            ),
            "next_week_forecast": (
                planning["next_week_forecast"]
            ),
            "dataset_type": "Synthetic",
            "backtest": query(
                """
                SELECT *
                FROM read_parquet(?)
                ORDER BY date
                """,
                [str(path)],
            ),
        }

    @app.get("/api/reports/{name}")
    def reports(name: str):

        return read_report(name)

    @lru_cache(maxsize=1)
    def get_classifier():

        model_path = (
            data_path
            / "models"
            / "transaction_classifier.joblib"
        )

        require_file(model_path)

        # Only load trusted, locally generated
        # model artifacts.
        return joblib.load(model_path)

    @app.post("/api/classify")
    def classify(
        payload: ClassificationRequest,
    ):

        if (
            payload.amount_cents == 0
            or not payload.description.strip()
        ):

            raise HTTPException(
                status_code=422,
                detail="Invalid transaction.",
            )

        artifact = get_classifier()

        model = artifact["model"]

        threshold = artifact["threshold"]

        features = pd.DataFrame(
            {
                "description": [
                    payload.description.strip()
                ],
                "amount_log": [
                    np.log1p(
                        abs(payload.amount_cents)
                    )
                ],
                "is_credit": [
                    int(
                        payload.amount_cents > 0
                    )
                ],
            }
        )

        probabilities = (
            model.predict_proba(features)[0]
        )

        index = int(
            probabilities.argmax()
        )

        probability = float(
            probabilities[index]
        )

        requires_review = (
            threshold is None
            or probability < threshold
        )

        return {
            "predicted_category": str(
                model.classes_[index]
            ),
            "confidence": round(
                probability,
                4,
            ),
            "requires_review": (
                requires_review
            ),
            "review_status": (
                "manual_review"
                if requires_review
                else "accepted"
            ),
            "dataset_type": (
                "Synthetic model demonstration"
            ),
        }

    return app


app = create_app()