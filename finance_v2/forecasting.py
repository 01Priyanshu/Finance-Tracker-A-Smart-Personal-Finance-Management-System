import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

TARGETS = [
    "income_cents",
    "expense_cents",
]

METHODS = [
    "naive",
    "moving_average",
    "ridge",
]


def build_weekly_cash_flow(
    transactions: pd.DataFrame,
) -> pd.DataFrame:

    if transactions.empty:
        raise ValueError(
            "Transaction data is empty."
        )

    amounts = transactions["amount_cents"]

    cash_flow = pd.DataFrame(
        {
            "posted_at": transactions[
                "posted_at"
            ],
            "income_cents": amounts.clip(
                lower=0
            ),
            "expense_cents": (
                -amounts.clip(upper=0)
            ),
        }
    )

    weekly = (
        cash_flow.set_index("posted_at")
        .resample("W-SUN")
        .sum()
        .sort_index()
    )

    # Exclude potentially incomplete
    # boundary weeks.
    weekly = weekly.iloc[1:-1].copy()

    if len(weekly) < 20:
        raise ValueError(
            "Insufficient weekly history."
        )

    weekly["net_cents"] = (
        weekly["income_cents"]
        - weekly["expense_cents"]
    )

    return weekly


def make_features(
    history: np.ndarray,
    forecast_date: pd.Timestamp,
) -> np.ndarray:

    if len(history) < 13:
        raise ValueError(
            "At least 13 historical weeks required."
        )

    week = int(
        forecast_date.isocalendar().week
    )

    return np.array(
        [
            history[-1],
            history[-2],
            history[-4],
            history[-4:].mean(),
            history[-13:].mean(),
            np.sin(2 * np.pi * week / 52.18),
            np.cos(2 * np.pi * week / 52.18),
        ],
        dtype=float,
    )


def fit_ridge(
    series: pd.Series,
):

    values = series.to_numpy(
        dtype=float
    )

    features = []
    targets = []

    for i in range(
        13,
        len(series),
    ):

        features.append(
            make_features(
                values[:i],
                series.index[i],
            )
        )

        targets.append(values[i])

    if not features:
        raise ValueError(
            "Insufficient model training history."
        )

    model = make_pipeline(
        StandardScaler(),
        Ridge(alpha=10.0),
    )

    model.fit(
        np.asarray(features),
        np.asarray(targets),
    )

    return model


def forecast_one_week(
    history: pd.Series,
    method: str,
    model=None,
) -> int:

    if len(history) < 13:
        raise ValueError(
            "Insufficient forecast history."
        )

    values = history.to_numpy(
        dtype=float
    )

    next_date = (
        history.index[-1]
        + pd.Timedelta(days=7)
    )

    if method == "naive":

        prediction = values[-1]

    elif method == "moving_average":

        prediction = values[-4:].mean()

    elif method == "ridge":

        if model is None:
            raise ValueError(
                "Ridge model must be fitted."
            )

        features = make_features(
            values,
            next_date,
        )

        prediction = model.predict(
            features.reshape(1, -1)
        )[0]

    else:
        raise ValueError(
            f"Unknown forecast method: {method}"
        )

    return max(
        0,
        int(round(prediction)),
    )


def backtest(
    weekly: pd.DataFrame,
    start_index: int,
    end_index: int,
    method: str,
) -> pd.DataFrame:

    if not (
        14 <= start_index
        < end_index
        <= len(weekly)
    ):
        raise ValueError(
            "Invalid backtest boundaries."
        )

    models = {}

    if method == "ridge":

        for target in TARGETS:

            models[target] = fit_ridge(
                weekly[target].iloc[
                    :start_index
                ]
            )

    records = []

    for i in range(
        start_index,
        end_index,
    ):

        record = {
            "date": weekly.index[i],
        }

        for target in TARGETS:

            history = weekly[target].iloc[
                :i
            ]

            prediction = forecast_one_week(
                history,
                method,
                models.get(target),
            )

            record[
                f"actual_{target}"
            ] = int(
                weekly[target].iloc[i]
            )

            record[
                f"predicted_{target}"
            ] = prediction

        record["actual_net_cents"] = (
            record["actual_income_cents"]
            - record["actual_expense_cents"]
        )

        record["predicted_net_cents"] = (
            record["predicted_income_cents"]
            - record[
                "predicted_expense_cents"
            ]
        )

        records.append(record)

    return pd.DataFrame(records)


def forecast_metrics(
    results: pd.DataFrame,
) -> dict:

    income_error = (
        results["actual_income_cents"]
        - results["predicted_income_cents"]
    ).abs()

    expense_error = (
        results["actual_expense_cents"]
        - results["predicted_expense_cents"]
    ).abs()

    net_error = (
        results["actual_net_cents"]
        - results["predicted_net_cents"]
    ).abs()

    actual_volume = (
        results["actual_income_cents"]
        + results["actual_expense_cents"]
    ).sum()

    combined_error = (
        income_error.sum()
        + expense_error.sum()
    )

    return {
        "forecast_weeks": len(results),
        "income_mae_dollars": round(
            float(income_error.mean()) / 100,
            2,
        ),
        "expense_mae_dollars": round(
            float(expense_error.mean()) / 100,
            2,
        ),
        "net_cash_flow_mae_dollars": round(
            float(net_error.mean()) / 100,
            2,
        ),
        "combined_wape_pct": round(
            float(
                combined_error
                / max(actual_volume, 1)
                * 100
            ),
            4,
        ),
    }


def select_model(
    weekly: pd.DataFrame,
    validation_start: int,
    test_start: int,
) -> tuple[str, dict]:

    validation_results = {}

    for method in METHODS:

        predictions = backtest(
            weekly,
            validation_start,
            test_start,
            method,
        )

        validation_results[method] = (
            forecast_metrics(predictions)
        )

    selected_method = min(
        validation_results,
        key=lambda method: validation_results[
            method
        ]["combined_wape_pct"],
    )

    return (
        selected_method,
        validation_results,
    )