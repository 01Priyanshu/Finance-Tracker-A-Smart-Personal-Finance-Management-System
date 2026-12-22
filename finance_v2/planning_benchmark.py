import json
from pathlib import Path
from time import perf_counter

import pandas as pd

from finance_v2.budget import (
    evaluate_budgets,
)
from finance_v2.forecasting import (
    METHODS,
    TARGETS,
    backtest,
    build_weekly_cash_flow,
    fit_ridge,
    forecast_metrics,
    forecast_one_week,
    select_model,
)


def run_planning_benchmark() -> dict:

    ledger = pd.read_parquet(
        "data/finance_v2/"
        "validated_transactions.parquet"
    )

    weekly = build_weekly_cash_flow(
        ledger
    )

    validation_start = int(
        weekly.index.searchsorted(
            pd.Timestamp("2024-07-01")
        )
    )

    test_start = int(
        weekly.index.searchsorted(
            pd.Timestamp("2025-01-01")
        )
    )

    selected, validation_metrics = (
        select_model(
            weekly,
            validation_start,
            test_start,
        )
    )

    print(
        f"\nSelected forecasting method: {selected}"
    )

    test_metrics = {}

    test_predictions = {}

    for method in METHODS:

        results = backtest(
            weekly,
            test_start,
            len(weekly),
            method,
        )

        test_predictions[method] = results

        test_metrics[method] = (
            forecast_metrics(results)
        )

    baseline_wape = test_metrics[
        "naive"
    ]["combined_wape_pct"]

    selected_wape = test_metrics[
        selected
    ]["combined_wape_pct"]

    improvement = (
        (
            baseline_wape
            - selected_wape
        )
        / max(baseline_wape, 1e-9)
        * 100
    )

    future = {
        "week_ending": str(
            (
                weekly.index[-1]
                + pd.Timedelta(days=7)
            ).date()
        ),
        "method": selected,
    }

    for target in TARGETS:

        model = (
            fit_ridge(weekly[target])
            if selected == "ridge"
            else None
        )

        future[target] = forecast_one_week(
            weekly[target],
            selected,
            model,
        )

    future["net_cents"] = (
        future["income_cents"]
        - future["expense_cents"]
    )

    start = perf_counter()

    budget_results, budget_summary = (
        evaluate_budgets(ledger)
    )

    budget_seconds = (
        perf_counter() - start
    )

    report = {
        "dataset_type": (
            "Synthetic financial transactions"
        ),
        "source_transactions": len(ledger),
        "forecasting": {
            "historical_weeks": len(weekly),
            "training_weeks": validation_start,
            "validation_weeks": (
                test_start
                - validation_start
            ),
            "test_weeks": (
                len(weekly)
                - test_start
            ),
            "selected_method": selected,
            "selection_metric": (
                "Validation combined WAPE"
            ),
            "validation_metrics": (
                validation_metrics
            ),
            "test_metrics": test_metrics,
            "selected_model_improvement_pct": (
                round(improvement, 4)
            ),
            "next_week_forecast": future,
        },
        "budget_analysis": {
            **budget_summary,
            "execution_seconds": round(
                budget_seconds,
                4,
            ),
        },
    }

    data_dir = Path(
        "data/finance_v2"
    )

    report_dir = Path(
        "reports/finance_v2"
    )

    data_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    weekly.reset_index().to_parquet(
        data_dir / "weekly_cash_flow.parquet",
        index=False,
    )

    test_predictions[selected].to_parquet(
        data_dir / "forecast_backtest.parquet",
        index=False,
    )

    budget_results.to_parquet(
        data_dir / "budget_variance.parquet",
        index=False,
    )

    output = (
        report_dir
        / "planning_benchmark.json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(
        json.dumps(
            report,
            indent=2,
        )
    )

    print(
        f"\nReport saved to: {output}"
    )

    return report


if __name__ == "__main__":
    run_planning_benchmark()