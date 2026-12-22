import numpy as np
import pandas as pd
import pytest

from finance_v2.anomaly_benchmark import (
    evaluate_ranking,
)
from finance_v2.anomaly_detection import (
    FinancialAnomalyDetector,
    inject_anomalies,
)
from finance_v2.ledger import (
    generate_transactions,
)


@pytest.fixture
def ledger():

    return generate_transactions(
        rows=5000,
        accounts=100,
    )


@pytest.fixture
def detector(ledger):

    return FinancialAnomalyDetector().fit(
        ledger
    )


def test_anomaly_injection_count(ledger):

    modified, scenarios = inject_anomalies(
        ledger,
        per_scenario=100,
    )

    assert len(modified) == len(ledger)

    assert (
        scenarios != "normal"
    ).sum() == 300


@pytest.mark.parametrize(
    "scenario",
    [
        "high_amount",
        "low_amount",
        "velocity_burst",
    ],
)
def test_scenario_counts(
    ledger,
    scenario,
):

    _, scenarios = inject_anomalies(
        ledger,
        per_scenario=100,
    )

    assert (
        scenarios == scenario
    ).sum() == 100


def test_transaction_ids_preserved(ledger):

    modified, _ = inject_anomalies(
        ledger,
        per_scenario=100,
    )

    assert modified[
        "transaction_id"
    ].is_unique

    pd.testing.assert_series_equal(
        ledger["transaction_id"],
        modified["transaction_id"],
    )


def test_amount_direction_preserved(ledger):

    modified, _ = inject_anomalies(
        ledger,
        per_scenario=100,
    )

    np.testing.assert_array_equal(
        np.sign(ledger["amount_cents"]),
        np.sign(modified["amount_cents"]),
    )


def test_contextual_features(
    ledger,
    detector,
):

    features = detector.build_features(
        ledger
    )

    assert len(features) == len(ledger)

    assert np.isfinite(
        features.to_numpy()
    ).all()


def test_anomaly_scores(
    ledger,
    detector,
):

    scores = detector.score(ledger)

    assert len(scores) == len(ledger)

    assert np.isfinite(
        scores["contextual_score"]
    ).all()

    assert np.isfinite(
        scores["isolation_score"]
    ).all()


def test_unseen_category(
    ledger,
    detector,
):

    sample = ledger.head(10).copy()

    sample.loc[
        sample.index[0],
        "category",
    ] = "Unseen Category"

    features = detector.build_features(
        sample
    )

    assert np.isfinite(
        features.to_numpy()
    ).all()


def test_detector_requires_training(ledger):

    detector = FinancialAnomalyDetector()

    with pytest.raises(ValueError):
        detector.score(ledger)


def test_fixed_alert_budget():

    scenarios = pd.Series(
        [
            "high_amount",
            "normal",
            "normal",
            "normal",
            "low_amount",
        ]
    )

    scores = [5, 1, 2, 3, 4]

    metrics, flags = evaluate_ranking(
        scenarios,
        scores,
        alert_rate=0.4,
    )

    assert flags.sum() == 2

    assert metrics["true_positives"] == 2

    assert metrics[
        "precision_at_alert_budget"
    ] == 1.0

    assert metrics[
        "recall_at_alert_budget"
    ] == 1.0


def test_invalid_alert_rate():

    with pytest.raises(ValueError):
        evaluate_ranking(
            pd.Series(["normal"]),
            [1],
            alert_rate=0,
        )


def test_score_length_mismatch():

    with pytest.raises(ValueError):
        evaluate_ranking(
            pd.Series(["normal"]),
            [1, 2],
        )


def test_insufficient_injection_rows(ledger):

    with pytest.raises(ValueError):
        inject_anomalies(
            ledger.head(10),
            per_scenario=100,
        )


def test_velocity_burst_detectable(ledger):

    modified, scenarios = inject_anomalies(
        ledger,
        per_scenario=100,
    )

    counts = (
        FinancialAnomalyDetector
        .daily_velocity(modified)
    )

    burst = scenarios == "velocity_burst"

    assert (
        counts.loc[burst] >= 10
    ).all()