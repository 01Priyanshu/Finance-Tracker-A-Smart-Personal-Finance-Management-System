import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from finance_v2.anomaly_detection import (
    FinancialAnomalyDetector,
    inject_anomalies,
)


def evaluate_ranking(
    scenarios: pd.Series,
    scores,
    alert_rate: float = 0.02,
) -> tuple[dict, np.ndarray]:

    if not 0 < alert_rate <= 1:
        raise ValueError(
            "Alert rate must be between 0 and 1."
        )

    truth = (
        scenarios != "normal"
    ).to_numpy()

    scores = np.asarray(
        scores,
        dtype=float,
    )

    if len(scores) != len(truth):
        raise ValueError(
            "Score length mismatch."
        )

    if not np.isfinite(scores).all():
        raise ValueError(
            "Scores must be finite."
        )

    if len(np.unique(truth)) != 2:
        raise ValueError(
            "Both normal and anomalous"
            " examples are required."
        )

    alert_count = max(
        1,
        int(np.ceil(
            len(scores) * alert_rate
        )),
    )

    ranked = np.argsort(
        -scores,
        kind="stable",
    )

    flagged = np.zeros(
        len(scores),
        dtype=bool,
    )

    flagged[
        ranked[:alert_count]
    ] = True

    scenario_metrics = {}

    for name in (
        "high_amount",
        "low_amount",
        "velocity_burst",
    ):

        mask = (
            scenarios == name
        ).to_numpy()

        total = int(mask.sum())

        detected = int(
            (mask & flagged).sum()
        )

        scenario_metrics[name] = {
            "total": total,
            "detected": detected,
            "recall": round(
                detected / max(total, 1),
                4,
            ),
        }

    metrics = {
        "average_precision": round(
            average_precision_score(
                truth,
                scores,
            ),
            4,
        ),
        "roc_auc": round(
            roc_auc_score(
                truth,
                scores,
            ),
            4,
        ),
        "precision_at_alert_budget": round(
            precision_score(
                truth,
                flagged,
                zero_division=0,
            ),
            4,
        ),
        "recall_at_alert_budget": round(
            recall_score(
                truth,
                flagged,
                zero_division=0,
            ),
            4,
        ),
        "f1_at_alert_budget": round(
            f1_score(
                truth,
                flagged,
                zero_division=0,
            ),
            4,
        ),
        "alerts_generated": int(
            flagged.sum()
        ),
        "true_positives": int(
            (truth & flagged).sum()
        ),
        "false_positives": int(
            (~truth & flagged).sum()
        ),
        "false_negatives": int(
            (truth & ~flagged).sum()
        ),
        "scenario_performance": (
            scenario_metrics
        ),
    }

    return metrics, flagged


def run_benchmark(
    per_scenario: int = 1000,
    alert_rate: float = 0.02,
) -> dict:

    ledger = pd.read_parquet(
        "data/finance_v2/"
        "validated_transactions.parquet"
    )

    cutoff = pd.Timestamp(
        "2025-01-01"
    )

    train = ledger.loc[
        ledger["posted_at"] < cutoff
    ].copy()

    test = ledger.loc[
        ledger["posted_at"] >= cutoff
    ].copy()

    if train.empty or test.empty:
        raise ValueError(
            "Chronological split is empty."
        )

    test, scenarios = inject_anomalies(
        test,
        per_scenario=per_scenario,
    )

    print(
        f"Historical training rows: {len(train):,}"
    )

    print(
        f"Holdout test rows: {len(test):,}"
    )

    detector = FinancialAnomalyDetector()

    start = perf_counter()

    detector.fit(train)

    training_seconds = (
        perf_counter() - start
    )

    start = perf_counter()

    scores = detector.score(test)

    scoring_seconds = (
        perf_counter() - start
    )

    methods = {
        "global_amount_baseline": (
            "baseline_score"
        ),
        "contextual_risk_scoring": (
            "contextual_score"
        ),
        "isolation_forest": (
            "isolation_score"
        ),
    }

    results = {}

    alert_masks = {}

    for name, score_column in methods.items():

        metrics, flagged = evaluate_ranking(
            scenarios,
            scores[score_column],
            alert_rate=alert_rate,
        )

        results[name] = metrics

        alert_masks[name] = flagged

        print(f"\n{name.upper()}")

        print(
            json.dumps(
                metrics,
                indent=2,
            )
        )

    baseline_ap = results[
        "global_amount_baseline"
    ]["average_precision"]

    contextual_ap = results[
        "contextual_risk_scoring"
    ]["average_precision"]

    isolation_ap = results[
        "isolation_forest"
    ]["average_precision"]

    contextual_improvement = (
        (contextual_ap - baseline_ap)
        / max(baseline_ap, 1e-9)
        * 100
    )

    isolation_improvement = (
        (isolation_ap - baseline_ap)
        / max(baseline_ap, 1e-9)
        * 100
    )

    alerts = test.assign(
        anomaly_score=scores[
            "contextual_score"
        ],
        anomaly_reason=scores[
            "reason"
        ],
        known_scenario=scenarios,
        requires_review=alert_masks[
            "contextual_risk_scoring"
        ],
    )

    alerts = (
        alerts.loc[
            alerts["requires_review"]
        ]
        .sort_values(
            "anomaly_score",
            ascending=False,
        )
    )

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

    alerts.to_parquet(
        data_dir / "anomaly_alerts.parquet",
        index=False,
    )

    report = {
        "dataset_type": (
            "Synthetic financial anomaly benchmark"
        ),
        "training_rows": len(train),
        "test_rows": len(test),
        "training_cutoff": str(cutoff),
        "injected_anomalies": int(
            (scenarios != "normal").sum()
        ),
        "alert_budget_pct": round(
            alert_rate * 100,
            2,
        ),
        "training_seconds": round(
            training_seconds,
            4,
        ),
        "combined_scoring_seconds": round(
            scoring_seconds,
            4,
        ),
        "combined_scoring_rows_per_second": round(
            len(test)
            / max(scoring_seconds, 1e-9),
            2,
        ),
        "results": results,
        "contextual_ap_improvement_pct": round(
            contextual_improvement,
            2,
        ),
        "isolation_ap_improvement_pct": round(
            isolation_improvement,
            2,
        ),
    }

    output = (
        report_dir
        / "anomaly_benchmark.json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(
        f"\nReport saved to: {output}"
    )

    return report


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--per-scenario",
        type=int,
        default=1000,
    )

    parser.add_argument(
        "--alert-rate",
        type=float,
        default=0.02,
    )

    args = parser.parse_args()

    run_benchmark(
        per_scenario=args.per_scenario,
        alert_rate=args.alert_rate,
    )


if __name__ == "__main__":
    main()