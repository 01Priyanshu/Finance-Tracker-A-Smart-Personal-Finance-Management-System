from pathlib import Path

import duckdb
import pandas as pd

QUERIES = {
    "cash_flow_summary": """
        SELECT
            CAST(SUM(
                CASE WHEN amount_cents > 0
                THEN amount_cents ELSE 0 END
            ) AS BIGINT) AS income_cents,
            CAST(SUM(
                CASE WHEN amount_cents < 0
                THEN -amount_cents ELSE 0 END
            ) AS BIGINT) AS expense_cents,
            CAST(SUM(amount_cents) AS BIGINT)
                AS net_cents
        FROM transactions
    """,
    "monthly_cash_flow": """
        SELECT
            strftime(posted_at, '%Y-%m') AS month,
            CAST(SUM(amount_cents) AS BIGINT)
                AS net_cents
        FROM transactions
        GROUP BY month
        ORDER BY month
    """,
    "category_expenses": """
        SELECT
            category,
            CAST(-SUM(amount_cents) AS BIGINT)
                AS expense_cents
        FROM transactions
        WHERE amount_cents < 0
        GROUP BY category
        ORDER BY category
    """,
    "top_spending_accounts": """
        SELECT
            account_id,
            CAST(-SUM(amount_cents) AS BIGINT)
                AS expense_cents
        FROM transactions
        WHERE amount_cents < 0
        GROUP BY account_id
        ORDER BY expense_cents DESC, account_id
        LIMIT 10
    """,
    "large_transaction_analysis": """
        SELECT
            category,
            COUNT(*) AS transaction_count,
            CAST(-SUM(amount_cents) AS BIGINT)
                AS expense_cents
        FROM transactions
        WHERE amount_cents <= -50000
        GROUP BY category
        ORDER BY category
    """,
}


class FinancialWarehouse:
    """Persistent analytical warehouse for validated records."""

    def __init__(
        self,
        database: str = ":memory:",
    ):
        self.connection = duckdb.connect(
            database
        )

    def load_parquet(
        self,
        path: str | Path,
    ) -> int:

        source = Path(path)

        if not source.is_file():
            raise FileNotFoundError(source)

        self.connection.execute(
            "BEGIN TRANSACTION"
        )

        try:
            self.connection.execute(
                """
                CREATE OR REPLACE TABLE
                    transactions AS
                SELECT *
                FROM read_parquet(?)
                """,
                [str(source.resolve())],
            )

            count = self.connection.execute(
                """
                SELECT COUNT(*)
                FROM transactions
                """
            ).fetchone()[0]

            self.connection.execute("COMMIT")

        except duckdb.Error:
            self.connection.execute("ROLLBACK")
            raise

        return int(count)

    def execute_workload(
        self,
        name: str,
    ) -> pd.DataFrame:

        if name not in QUERIES:
            raise ValueError(
                f"Unknown workload: {name}"
            )

        return self.connection.execute(
            QUERIES[name]
        ).fetchdf()

    def close(self):
        self.connection.close()