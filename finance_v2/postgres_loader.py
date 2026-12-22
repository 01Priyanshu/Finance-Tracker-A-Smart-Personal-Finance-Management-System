import json
import os
from pathlib import Path
from time import perf_counter

import pandas as pd
import psycopg

COLUMNS = [
    "transaction_id",
    "account_id",
    "posted_at",
    "amount_cents",
    "currency",
    "transaction_type",
    "category",
    "merchant",
]


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS public.transactions (
    transaction_id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL
        CHECK (account_id > 0),
    posted_at TIMESTAMP NOT NULL,
    amount_cents BIGINT NOT NULL
        CHECK (amount_cents <> 0),
    currency VARCHAR(3) NOT NULL
        CHECK (currency = 'USD'),
    transaction_type TEXT NOT NULL
        CHECK (
            transaction_type
            IN ('credit', 'debit')
        ),
    category TEXT NOT NULL,
    merchant TEXT NOT NULL,
    CONSTRAINT valid_transaction_direction
        CHECK (
            (
                transaction_type = 'credit'
                AND amount_cents > 0
            )
            OR
            (
                transaction_type = 'debit'
                AND amount_cents < 0
            )
        )
)
"""


COPY_SQL = """
COPY public.transactions (
    transaction_id,
    account_id,
    posted_at,
    amount_cents,
    currency,
    transaction_type,
    category,
    merchant
)
FROM STDIN WITH (FORMAT CSV)
"""


def load_transactions(
    input_path: str,
    batch_size: int = 50000,
) -> dict:

    if batch_size < 1:
        raise ValueError(
            "Batch size must be positive."
        )

    dataframe = pd.read_parquet(input_path)

    expected_count = len(dataframe)

    expected_total = int(
        dataframe["amount_cents"].sum()
    )

    password = os.environ.get(
        "LEDGER_DB_PASSWORD"
    )

    if not password:
        raise ValueError(
            "Set LEDGER_DB_PASSWORD first."
        )

    start = perf_counter()

    with psycopg.connect(
        host="127.0.0.1",
        port=5434,
        dbname="ledgerlens",
        user="postgres",
        password=password,
        connect_timeout=10,
    ) as connection, connection.cursor() as cursor:

        cursor.execute(CREATE_TABLE)

        # Replace the demo snapshot atomically.
        cursor.execute(
            "TRUNCATE public.transactions"
        )

        with cursor.copy(COPY_SQL) as copy:

            for offset in range(
                0,
                len(dataframe),
                batch_size,
            ):
                batch = dataframe.iloc[
                    offset:offset + batch_size
                ][COLUMNS]

                copy.write(
                    batch.to_csv(
                        index=False,
                        header=False,
                    )
                )

        cursor.execute(
            """
                CREATE INDEX IF NOT EXISTS
                    idx_transactions_account_date
                ON public.transactions (
                    account_id,
                    posted_at
                )
                """
        )

        cursor.execute(
            """
                CREATE INDEX IF NOT EXISTS
                    idx_transactions_posted_at
                ON public.transactions (
                    posted_at
                )
                """
        )

        cursor.execute(
            """
                ANALYZE public.transactions
                """
        )

        cursor.execute(
            """
                SELECT
                    COUNT(*),
                    COALESCE(
                        SUM(amount_cents),
                        0
                    )
                FROM public.transactions
                """
        )

        count, total = cursor.fetchone()

        if int(count) != expected_count:
            raise ValueError(
                "Transaction count mismatch."
            )

        if int(total) != expected_total:
            raise ValueError(
                "Financial balance mismatch."
            )

    elapsed = perf_counter() - start

    return {
        "database": "PostgreSQL",
        "dataset_type": "Synthetic financial records",
        "rows_loaded": int(count),
        "expected_rows": expected_count,
        "net_amount_cents": int(total),
        "expected_net_amount_cents": expected_total,
        "count_verified": True,
        "balance_verified": True,
        "batch_size": batch_size,
        "load_seconds": round(elapsed, 4),
        "rows_per_second": round(
            count / max(elapsed, 1e-9),
            2,
        ),
    }


def main():

    result = load_transactions(
        "data/finance_v2/"
        "validated_transactions.parquet"
    )

    output = Path(
        "reports/finance_v2/postgres_load.json"
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()