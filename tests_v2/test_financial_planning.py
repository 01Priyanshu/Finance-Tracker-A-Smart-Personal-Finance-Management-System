import numpy as np
import pandas as pd
import pytest

from finance_v2.budget import (
    evaluate_budgets,
)
from finance_v2.forecasting import (
    backtest,
    build_weekly_cash_flow,
    fit_ridge,
    forecast_metrics,
    forecast_one_week,
    make_features,
    select_model,
)
from finance_v2.ledger import (
    generate_transactions,
)


@pytest.fixture
def ledger():

    return generate_transactions(
        rows=10000,
        accounts=100,
    )


@pytest.fixture
def weekly(ledger):

    return build_weekly_cash_flow(
        ledger
    )


def test_weekly_aggregation(weekly):

    assert len(weekly) > 100

    assert weekly.index.is_monotonic_increasing


def test_nonnegative_cash_flows(weekly):

    assert (
        weekly["income_cents"] >= 0
    ).all()

    assert (
        weekly["expense_cents"] >= 0
    ).all()


def test_net_cash_flow_identity(weekly):

    pd.testing.assert_series_equal(
        weekly["net_cents"],
        (
            weekly["income_cents"]
            - weekly["expense_cents"]
        ),
        check_names=False,
    )


def test_feature_generation(weekly):

    features = make_features(
        weekly["income_cents"]
        .iloc[:20]
        .to_numpy(),
        weekly.index[20],
    )

    assert features.shape == (7,)

    assert np.isfinite(features).all()


def test_naive_forecast(weekly):

    series = weekly["income_cents"]

    prediction = forecast_one_week(
        series,
        "naive",
    )

    assert prediction == series.iloc[-1]


def test_moving_average_forecast(weekly):

    series = weekly["income_cents"]

    prediction = forecast_one_week(
        series,
        "moving_average",
    )

    expected = int(
        round(series.iloc[-4:].mean())
    )

    assert prediction == expected


def test_ridge_forecast(weekly):

    series = weekly["income_cents"]

    model = fit_ridge(
        series.iloc[:80]
    )

    prediction = forecast_one_week(
        series.iloc[:80],
        "ridge",
        model,
    )

    assert prediction >= 0


def test_invalid_method(weekly):

    with pytest.raises(ValueError):

        forecast_one_week(
            weekly["income_cents"],
            "unknown",
        )


def test_backtest_size(weekly):

    results = backtest(
        weekly,
        80,
        100,
        "moving_average",
    )

    assert len(results) == 20


def test_forecast_metrics(weekly):

    results = backtest(
        weekly,
        80,
        100,
        "naive",
    )

    metrics = forecast_metrics(
        results
    )

    assert metrics[
        "forecast_weeks"
    ] == 20

    assert metrics[
        "combined_wape_pct"
    ] >= 0


def test_model_selection(weekly):

    selected, metrics = select_model(
        weekly,
        validation_start=60,
        test_start=100,
    )

    assert selected in metrics

    assert len(metrics) == 3


def test_temporal_forecasting(weekly):

    original = backtest(
        weekly,
        80,
        85,
        "moving_average",
    )

    modified = weekly.copy()

    modified.loc[
        modified.index[81:],
        "income_cents",
    ] *= 10

    changed = backtest(
        modified,
        80,
        85,
        "moving_average",
    )

    assert (
        original.iloc[0][
            "predicted_income_cents"
        ]
        == changed.iloc[0][
            "predicted_income_cents"
        ]
    )


def test_budget_variance_identity(ledger):

    rows, _ = evaluate_budgets(
        ledger
    )

    pd.testing.assert_series_equal(
        rows["variance_cents"],
        (
            rows["actual_cents"]
            - rows["budget_cents"]
        ),
        check_names=False,
    )


def test_budget_summary(ledger):

    rows, summary = evaluate_budgets(
        ledger
    )

    assert summary[
        "total_actual_cents"
    ] == rows["actual_cents"].sum()

    assert summary[
        "total_budget_cents"
    ] == rows["budget_cents"].sum()


def test_budget_nonnegative(ledger):

    rows, _ = evaluate_budgets(
        ledger
    )

    assert (
        rows["budget_cents"] >= 0
    ).all()

    assert (
        rows["actual_cents"] >= 0
    ).all()


def test_budget_has_status(ledger):

    rows, _ = evaluate_budgets(
        ledger
    )

    assert set(rows["status"]).issubset(
        {
            "within_budget",
            "over_budget",
            "unbudgeted_expense",
        }
    )


def test_invalid_budget_month(ledger):

    with pytest.raises(ValueError):

        evaluate_budgets(
            ledger,
            target_month="2027-01",
        )