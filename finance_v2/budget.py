import pandas as pd


def evaluate_budgets(
    transactions: pd.DataFrame,
    target_month: str | None = None,
) -> tuple[pd.DataFrame, dict]:

    if transactions.empty:
        raise ValueError(
            "Transaction data is empty."
        )

    expenses = transactions.loc[
        transactions["amount_cents"] < 0
    ].copy()

    if expenses.empty:
        raise ValueError(
            "No expense transactions found."
        )

    expenses["month"] = (
        expenses["posted_at"]
        .dt.to_period("M")
    )

    if target_month is None:

        # Conservatively exclude the latest
        # potentially incomplete month.
        target = (
            transactions["posted_at"]
            .max()
            .to_period("M")
            - 1
        )

    else:

        target = pd.Period(
            target_month,
            freq="M",
        )

    history_months = pd.period_range(
        end=target - 1,
        periods=3,
        freq="M",
    )

    first_complete_month = (
        transactions["posted_at"]
        .min()
        .to_period("M")
        + 1
    )

    if history_months[0] < first_complete_month:
        raise ValueError(
            "At least three complete historical"
            " months are required."
        )

    latest_complete_month = (
        transactions["posted_at"]
        .max()
        .to_period("M")
        - 1
    )

    if target > latest_complete_month:
        raise ValueError(
            "Target month may be incomplete."
        )

    selected_months = [
        *history_months,
        target,
    ]

    selected = expenses.loc[
        expenses["month"].isin(
            selected_months
        )
    ].copy()

    selected["expense_cents"] = (
        -selected["amount_cents"]
    )

    monthly = (
        selected.groupby(
            [
                "account_id",
                "category",
                "month",
            ]
        )["expense_cents"]
        .sum()
        .unstack(fill_value=0)
        .reindex(
            columns=selected_months,
            fill_value=0,
        )
    )

    history_total = monthly[
        history_months
    ].sum(axis=1)

    # Illustrative budget policy:
    # 110% of three-month historical mean.
    # Integer arithmetic preserves cents.
    planned_budget = (
        history_total * 11 + 15
    ) // 30

    actual_expenses = monthly[target]

    result = pd.DataFrame(
        {
            "budget_cents": planned_budget,
            "actual_cents": actual_expenses,
        }
    ).reset_index()

    result["variance_cents"] = (
        result["actual_cents"]
        - result["budget_cents"]
    )

    result["status"] = "within_budget"

    result.loc[
        result["variance_cents"] > 0,
        "status",
    ] = "over_budget"

    result.loc[
        (
            result["budget_cents"] == 0
        )
        & (
            result["actual_cents"] > 0
        ),
        "status",
    ] = "unbudgeted_expense"

    result["variance_pct"] = (
        result["variance_cents"]
        / result["budget_cents"].replace(
            0,
            float("nan"),
        )
        * 100
    ).round(2)

    over_budget = result.loc[
        result["status"] == "over_budget"
    ]

    unbudgeted = result.loc[
        result["status"]
        == "unbudgeted_expense"
    ]

    summary = {
        "target_month": str(target),
        "budget_policy": (
            "110% of trailing three-month"
            " average synthetic expenses"
        ),
        "account_category_combinations": (
            len(result)
        ),
        "accounts_analyzed": int(
            result["account_id"].nunique()
        ),
        "total_budget_cents": int(
            result["budget_cents"].sum()
        ),
        "total_actual_cents": int(
            result["actual_cents"].sum()
        ),
        "net_variance_cents": int(
            result["variance_cents"].sum()
        ),
        "over_budget_combinations": len(
            over_budget
        ),
        "unbudgeted_combinations": len(
            unbudgeted
        ),
        "accounts_with_overruns": int(
            over_budget["account_id"].nunique()
        ),
        "gross_budget_overrun_cents": int(
            over_budget[
                "variance_cents"
            ].sum()
        ),
        "unbudgeted_expense_cents": int(
            unbudgeted["actual_cents"].sum()
        ),
    }

    result = result.sort_values(
        "variance_cents",
        ascending=False,
    ).reset_index(drop=True)

    return result, summary