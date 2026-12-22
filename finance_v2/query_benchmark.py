import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import pandas as pd

from finance_v2.warehouse import (
    QUERIES,
    FinancialWarehouse,
)


def pandas_workload(
    df: pd.DataFrame,
    name: str,
) -> pd.DataFrame:

    if name == "cash_flow_summary":
        amounts = df["amount_cents"]

        return pd.DataFrame(
            {
                "income_cents": [
                    amounts[amounts > 0].sum()
                ],
                "expense_cents": [
                    -amounts[amounts < 0].sum()
                ],
                "net_cents": [amounts.sum()],
            }
        )

    if name == "monthly_cash_flow":
        return (
            df.assign(
                month=df["posted_at"]
                .dt.strftime("%Y-%m")
            )
            .groupby(
                "month",
                as_index=False,
            )
            .agg(
                net_cents=(
                    "amount_cents",
                    "sum",
                )
            )
        )

    if name in {
        "category_expenses",
        "top_spending_accounts",
    }:
        expenses = df.loc[
            df["amount_cents"] < 0
        ]

        group = (
            "category"
            if name == "category_expenses"
            else "account_id"
        )

        result = (
            expenses.groupby(
                group,
                as_index=False,
            )
            .agg(
                expense_cents=(
                    "amount_cents",
                    "sum",
                )
            )
        )

        result["expense_cents"] *= -1

        if name == "top_spending_accounts":
            return (
                result.sort_values(
                    [
                        "expense_cents",
                        "account_id",
                    ],
                    ascending=[False, True],
                )
                .head(10)
                .reset_index(drop=True)
            )

        return result

    if name == "large_transaction_analysis":
        large = df.loc[
            df["amount_cents"] <= -50000
        ]

        result = (
            large.groupby(
                "category",
                as_index=False,
            )
            .agg(
                transaction_count=(
                    "transaction_id",
                    "size",
                ),
                expense_cents=(
                    "amount_cents",
                    "sum",
                ),
            )
        )

        result["expense_cents"] *= -1

        return result

    raise ValueError(
        f"Unknown workload: {name}"
    )


def benchmark_queries(
    input_path: str,
    repeats: int = 7,
) -> dict:

    if repeats < 1:
        raise ValueError(
            "Repeats must be positive."
        )

    start = perf_counter()

    dataframe = pd.read_parquet(
        input_path
    )

    pandas_load_seconds = (
        perf_counter() - start
    )

    database_path = Path(
        "data/finance_v2/warehouse.duckdb"
    )

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    warehouse = FinancialWarehouse(
        str(database_path)
    )

    try:
        start = perf_counter()

        row_count = warehouse.load_parquet(
            input_path
        )

        warehouse_load_seconds = (
            perf_counter() - start
        )

        reports = []

        for workload in QUERIES:

            # Warm up both implementations.
            expected = pandas_workload(
                dataframe,
                workload,
            )

            actual = warehouse.execute_workload(
                workload
            )

            # Verify analytical correctness
            # before timing comparisons.
            pd.testing.assert_frame_equal(
                expected.reset_index(drop=True),
                actual.reset_index(drop=True),
                check_dtype=False,
                check_exact=True,
            )

            pandas_times = []
            duckdb_times = []

            for _ in range(repeats):

                start = perf_counter()

                pandas_workload(
                    dataframe,
                    workload,
                )

                pandas_times.append(
                    (perf_counter() - start)
                    * 1000
                )

                start = perf_counter()

                warehouse.execute_workload(
                    workload
                )

                duckdb_times.append(
                    (perf_counter() - start)
                    * 1000
                )

            pandas_ms = median(pandas_times)

            duckdb_ms = median(duckdb_times)

            reduction = (
                1 - duckdb_ms / pandas_ms
            ) * 100

            speedup = pandas_ms / duckdb_ms

            reports.append(
                {
                    "workload": workload,
                    "verified": True,
                    "pandas_median_ms": round(
                        pandas_ms, 4
                    ),
                    "duckdb_median_ms": round(
                        duckdb_ms, 4
                    ),
                    "speedup": round(
                        speedup, 2
                    ),
                    "latency_reduction_pct": round(
                        reduction, 2
                    ),
                }
            )

            print(
                f"\n{workload}"
                f"\nPandas: {pandas_ms:.3f} ms"
                f"\nDuckDB: {duckdb_ms:.3f} ms"
                f"\nSpeedup: {speedup:.2f}x"
                f"\nReduction: {reduction:.2f}%"
                "\nResults: VERIFIED"
            )

        return {
            "dataset_rows": row_count,
            "dataset_type": (
                "Validated synthetic financial records"
            ),
            "repeats": repeats,
            "methodology": (
                "Same preloaded data, warm-up,"
                " median execution and result"
                " materialization latency."
            ),
            "pandas_load_seconds": round(
                pandas_load_seconds, 4
            ),
            "warehouse_load_seconds": round(
                warehouse_load_seconds, 4
            ),
            "verified_workloads": len(reports),
            "results": reports,
        }

    finally:
        warehouse.close()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        default=(
            "data/finance_v2/"
            "validated_transactions.parquet"
        ),
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=7,
    )

    args = parser.parse_args()

    report = benchmark_queries(
        args.input,
        args.repeats,
    )

    output = Path(
        "reports/finance_v2/query_benchmark.json"
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(
        f"\nBenchmark saved to: {output}"
    )


if __name__ == "__main__":
    main()