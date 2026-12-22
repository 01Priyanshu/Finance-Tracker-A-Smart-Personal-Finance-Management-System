import pandas as pd

REQUIRED_COLUMNS = {
    "transaction_id",
    "account_id",
    "posted_at",
    "amount_cents",
    "currency",
    "transaction_type",
    "category",
    "merchant",
}


def validate_transactions(
    transactions: pd.DataFrame,
) -> dict:
    """Validate transaction integrity and quarantine defects."""

    missing_columns = (
        REQUIRED_COLUMNS
        - set(transactions.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing columns: {sorted(missing_columns)}"
        )

    df = transactions.reset_index(
        drop=True
    ).copy()

    for column in (
        "transaction_id",
        "account_id",
        "amount_cents",
    ):
        if not pd.api.types.is_integer_dtype(
            df[column]
        ):
            raise ValueError(
                f"{column} must contain integers."
            )

    if not pd.api.types.is_datetime64_any_dtype(
        df["posted_at"]
    ):
        raise ValueError(
            "posted_at must contain timestamps."
        )

    duplicate = df.duplicated(
        keep="first"
    )

    repeated_ids = df.loc[
        df["transaction_id"].duplicated(
            keep=False
        )
    ].drop_duplicates()

    conflicting_ids = repeated_ids.loc[
        repeated_ids[
            "transaction_id"
        ].duplicated(keep=False),
        "transaction_id",
    ]

    conflicts = df[
        "transaction_id"
    ].isin(conflicting_ids)

    invalid_id = (
        df["transaction_id"].isna()
        | (df["transaction_id"] <= 0)
        | df["account_id"].isna()
        | (df["account_id"] <= 0)
    )

    invalid_currency = (
        df["currency"] != "USD"
    ) | df["currency"].isna()

    invalid_amount = (
        df["amount_cents"].isna()
        | (df["amount_cents"] == 0)
    )

    invalid_type = ~df[
        "transaction_type"
    ].isin(["credit", "debit"])

    invalid_direction = (
        (
            (df["transaction_type"] == "credit")
            & (df["amount_cents"] < 0)
        )
        | (
            (df["transaction_type"] == "debit")
            & (df["amount_cents"] > 0)
        )
    )

    invalid_date = df["posted_at"].isna()

    missing_metadata = (
        df["category"].astype("string")
        .fillna("").str.strip().eq("")
        | df["merchant"].astype("string")
        .fillna("").str.strip().eq("")
    )

    rules = {
        "conflicting_transaction_id": conflicts,
        "duplicate_transaction": duplicate,
        "invalid_identifier": invalid_id,
        "invalid_currency": invalid_currency,
        "invalid_amount": invalid_amount,
        "invalid_transaction_type": invalid_type,
        "invalid_amount_direction": invalid_direction,
        "invalid_timestamp": invalid_date,
        "missing_metadata": missing_metadata,
    }

    reasons = pd.Series(
        "",
        index=df.index,
        dtype="string",
    )

    rule_counts = {}

    for rule, mask in rules.items():
        mask = mask.fillna(False)

        rule_counts[rule] = int(mask.sum())

        reasons.loc[
            mask & reasons.eq("")
        ] = rule

    rejected_mask = reasons.ne("")

    accepted = df.loc[
        ~rejected_mask
    ].copy()

    rejected = df.loc[
        rejected_mask
    ].copy()

    rejected["quality_reason"] = reasons.loc[
        rejected_mask
    ]

    total_rows = len(df)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "report": {
            "total_rows": total_rows,
            "accepted_rows": len(accepted),
            "rejected_rows": len(rejected),
            "acceptance_rate": round(
                len(accepted)
                / max(total_rows, 1)
                * 100,
                4,
            ),
            "rule_counts": rule_counts,
        },
    }


def reconcile_accounts(
    transactions: pd.DataFrame,
    statement_controls: pd.DataFrame,
) -> pd.DataFrame:
    """Compare ledger results against statement control totals."""

    actual = (
        transactions.groupby(
            "account_id",
            as_index=False,
        )
        .agg(
            actual_count=(
                "transaction_id",
                "size",
            ),
            actual_amount_cents=(
                "amount_cents",
                "sum",
            ),
        )
    )

    actual = actual.astype("Int64")

    expected = statement_controls.rename(
        columns={
            "transaction_count": "expected_count",
            "net_amount_cents": (
                "expected_amount_cents"
            ),
        }
    ).astype("Int64")

    comparison = expected.merge(
        actual,
        on="account_id",
        how="outer",
        validate="one_to_one",
        indicator=True,
    )

    numeric_columns = [
        "expected_count",
        "actual_count",
        "expected_amount_cents",
        "actual_amount_cents",
    ]

    comparison[numeric_columns] = (
        comparison[numeric_columns]
        .fillna(0)
        .astype("int64")
    )

    comparison["count_difference"] = (
        comparison["actual_count"]
        - comparison["expected_count"]
    )

    comparison["amount_difference_cents"] = (
        comparison["actual_amount_cents"]
        - comparison["expected_amount_cents"]
    )

    comparison["reconciled"] = (
        (comparison["_merge"] == "both")
        & comparison["count_difference"].eq(0)
        & comparison["amount_difference_cents"].eq(0)
    )

    return comparison