import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from finance_v2.ledger import (
    build_statement_controls,
    generate_transactions,
    inject_quality_defects,
)
from finance_v2.quality import (
    reconcile_accounts,
    validate_transactions,
)


def run_benchmark(
    rows: int,
    accounts: int,
    defects_per_rule: int,
) -> dict:

    data_dir = Path("data/finance_v2")
    report_dir = Path("reports/finance_v2")

    data_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        f"\nGenerating {rows:,} transactions..."
    )

    start = perf_counter()

    clean = generate_transactions(
        rows=rows,
        accounts=accounts,
    )

    generation_seconds = (
        perf_counter() - start
    )

    controls = build_statement_controls(
        clean
    )

    baseline_reconciliation = reconcile_accounts(
        clean,
        controls,
    )

    raw, expected_defects = (
        inject_quality_defects(
            clean,
            per_rule=defects_per_rule,
        )
    )

    del clean

    raw_path = data_dir / "raw_transactions.parquet"

    raw.to_parquet(
        raw_path,
        index=False,
    )

    controls.to_parquet(
        data_dir / "statement_controls.parquet",
        index=False,
    )

    del raw

    print("Running ETL and validation...")

    start = perf_counter()

    loaded = pd.read_parquet(raw_path)

    read_seconds = perf_counter() - start

    start = perf_counter()

    result = validate_transactions(
        loaded
    )

    validation_seconds = (
        perf_counter() - start
    )

    actual_defects = (
        result["rejected"]
        .index.to_numpy()
    )

    true_positive = len(
        np.intersect1d(
            expected_defects,
            actual_defects,
        )
    )

    false_positive = len(
        np.setdiff1d(
            actual_defects,
            expected_defects,
        )
    )

    false_negative = len(
        np.setdiff1d(
            expected_defects,
            actual_defects,
        )
    )

    precision = true_positive / max(
        true_positive + false_positive,
        1,
    )

    recall = true_positive / max(
        true_positive + false_negative,
        1,
    )

    start = perf_counter()

    reconciliation = reconcile_accounts(
        result["accepted"],
        controls,
    )

    reconciliation_seconds = (
        perf_counter() - start
    )

    print("Writing processed datasets...")

    start = perf_counter()

    result["accepted"].to_parquet(
        data_dir / "validated_transactions.parquet",
        index=False,
    )

    result["rejected"].to_parquet(
        data_dir / "quarantined_transactions.parquet",
        index=False,
    )

    reconciliation.to_parquet(
        data_dir / "reconciliation.parquet",
        index=False,
    )

    write_seconds = perf_counter() - start

    total_etl_seconds = (
        read_seconds
        + validation_seconds
        + reconciliation_seconds
        + write_seconds
    )

    raw_rows = len(loaded)

    report = {
        "dataset_type": (
            "Synthetic financial transactions"
        ),
        "source_rows": rows,
        "raw_rows": raw_rows,
        "accounts_generated": len(controls),
        "generation_seconds": round(
            generation_seconds, 4
        ),
        "read_seconds": round(
            read_seconds, 4
        ),
        "validation_seconds": round(
            validation_seconds, 4
        ),
        "reconciliation_seconds": round(
            reconciliation_seconds, 4
        ),
        "write_seconds": round(
            write_seconds, 4
        ),
        "total_etl_seconds": round(
            total_etl_seconds, 4
        ),
        "etl_rows_per_second": round(
            raw_rows / max(
                total_etl_seconds, 1e-9
            ),
            2,
        ),
        "raw_file_size_mib": round(
            raw_path.stat().st_size / 1024**2,
            2,
        ),
        "data_quality": result["report"],
        "defect_detection": {
            "injected_defects": len(
                expected_defects
            ),
            "true_positives": true_positive,
            "false_positives": false_positive,
            "false_negatives": false_negative,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
        },
        "reconciliation": {
            "clean_accounts_reconciled": int(
                baseline_reconciliation[
                    "reconciled"
                ].sum()
            ),
            "clean_total_accounts": len(
                baseline_reconciliation
            ),
            "processed_accounts_reconciled": int(
                reconciliation[
                    "reconciled"
                ].sum()
            ),
            "accounts_with_discrepancies": int(
                (~reconciliation[
                    "reconciled"
                ]).sum()
            ),
            "absolute_difference_cents": int(
                reconciliation[
                    "amount_difference_cents"
                ].abs().sum()
            ),
        },
    }

    output = (
        report_dir
        / f"benchmark_{rows}.json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nLEDGERLENS BENCHMARK")
    print("=" * 50)

    print(
        json.dumps(report, indent=2)
    )

    print(
        f"\nReport saved to: {output}"
    )

    return report


def main():
    parser = argparse.ArgumentParser(
        description=(
            "LedgerLens financial data benchmark"
        )
    )

    parser.add_argument(
        "--rows",
        type=int,
        default=1_000_000,
    )

    parser.add_argument(
        "--accounts",
        type=int,
        default=10_000,
    )

    parser.add_argument(
        "--defects-per-rule",
        type=int,
        default=2500,
    )

    args = parser.parse_args()

    run_benchmark(
        rows=args.rows,
        accounts=args.accounts,
        defects_per_rule=args.defects_per_rule,
    )


if __name__ == "__main__":
    main()