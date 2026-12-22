"""Reproduce the LedgerLens V2 synthetic demonstration."""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT_DIR / "data" / "finance_v2"
REPORT_DIR = ROOT_DIR / "reports" / "finance_v2"

REQUIRED_DATA = (
    "raw_transactions.parquet",
    "validated_transactions.parquet",
    "quarantined_transactions.parquet",
    "statement_controls.parquet",
    "reconciliation.parquet",
    "warehouse.duckdb",
    "anomaly_alerts.parquet",
    "budget_variance.parquet",
    "forecast_backtest.parquet",
    "weekly_cash_flow.parquet",
    "models/transaction_classifier.joblib",
)

REQUIRED_REPORTS = (
    "benchmark_1000000.json",
    "query_benchmark.json",
    "ml_benchmark.json",
    "anomaly_benchmark.json",
    "planning_benchmark.json",
)


def run_module(module: str, *arguments: str):
    """Execute a reproducible pipeline stage."""

    print(
        f"\nRunning: finance_v2.{module}",
        flush=True,
    )

    started = time.perf_counter()

    subprocess.run(
        [
            sys.executable,
            "-m",
            f"finance_v2.{module}",
            *arguments,
        ],
        cwd=ROOT_DIR,
        check=True,
    )

    elapsed = time.perf_counter() - started

    print(
        f"Completed in {elapsed:.2f} seconds.",
        flush=True,
    )


def verify_artifacts(with_postgres: bool = False):
    """Verify that expected demonstration artifacts exist."""

    expected = [
        DATA_DIR / name
        for name in REQUIRED_DATA
    ]

    expected.extend(
        REPORT_DIR / name
        for name in REQUIRED_REPORTS
    )

    if with_postgres:
        expected.append(
            REPORT_DIR / "postgres_load.json"
        )

    missing = [
        path
        for path in expected
        if not path.is_file()
        or path.stat().st_size == 0
    ]

    print("\nARTIFACT VALIDATION")
    print("=" * 60)

    for path in expected:
        status = (
            "MISSING"
            if path in missing
            else "AVAILABLE"
        )

        print(
            f"{status:10} "
            f"{path.relative_to(ROOT_DIR)}"
        )

    if missing:
        raise RuntimeError(
            f"{len(missing)} required artifacts "
            "are missing or empty."
        )

    print(
        f"\nAll {len(expected)} required "
        "artifacts are available."
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Generate the LedgerLens V2 "
            "synthetic demonstration environment."
        )
    )

    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Check existing artifacts without changing them.",
    )

    parser.add_argument(
        "--with-postgres",
        action="store_true",
        help="Also execute the optional PostgreSQL benchmark.",
    )

    args = parser.parse_args()

    started = time.perf_counter()

    print("=" * 60)
    print("LEDGERLENS V2")
    print("Synthetic Financial Intelligence Platform")
    print("Developer: Priyanshu Patra")
    print("=" * 60)

    if args.verify_only:
        verify_artifacts(args.with_postgres)
        return

    existing = [
        path
        for directory in (DATA_DIR, REPORT_DIR)
        if directory.exists()
        for path in directory.rglob("*")
        if path.is_file()
    ]

    if existing:
        raise RuntimeError(
            "Existing demonstration artifacts found. "
            "Use --verify-only or run in a fresh clone "
            "to avoid overwriting benchmark results."
        )

    if (
        args.with_postgres
        and not os.environ.get("LEDGER_DB_PASSWORD")
    ):
        raise RuntimeError(
            "LEDGER_DB_PASSWORD is required "
            "for the PostgreSQL benchmark."
        )

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    run_module(
        "benchmark",
        "--rows",
        "1000000",
        "--accounts",
        "10000",
        "--defects-per-rule",
        "2500",
    )

    run_module(
        "query_benchmark",
        "--repeats",
        "7",
    )

    run_module(
        "ml_benchmark",
        "--rows",
        "100000",
    )

    run_module(
        "anomaly_benchmark",
        "--per-scenario",
        "1000",
        "--alert-rate",
        "0.02",
    )

    run_module("planning_benchmark")

    if args.with_postgres:
        run_module("postgres_loader")
    else:
        print(
            "\nOptional PostgreSQL benchmark skipped."
        )

    verify_artifacts(args.with_postgres)

    elapsed = time.perf_counter() - started

    print("\n" + "=" * 60)
    print("BOOTSTRAP COMPLETED SUCCESSFULLY")
    print(f"Total runtime: {elapsed:.2f} seconds")
    print("=" * 60)


if __name__ == "__main__":
    main()