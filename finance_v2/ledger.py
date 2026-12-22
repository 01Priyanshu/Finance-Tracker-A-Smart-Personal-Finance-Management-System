import numpy as np
import pandas as pd

CATEGORIES = [
    "Salary",
    "Freelance",
    "Other Income",
    "Groceries",
    "Transport",
    "Shopping",
    "Utilities",
    "Rent",
    "Healthcare",
    "Entertainment",
    "Dining",
    "Insurance",
]

MERCHANTS = [
    "Payroll Services",
    "Professional Services",
    "Incoming Transfer",
    "Grocery Market",
    "Transit Services",
    "Retail Store",
    "Utility Provider",
    "Property Management",
    "Medical Services",
    "Digital Subscription",
    "Restaurant",
    "Insurance Provider",
]

PROBABILITIES = [
    0.06,
    0.03,
    0.02,
    0.17,
    0.12,
    0.14,
    0.08,
    0.04,
    0.06,
    0.08,
    0.14,
    0.06,
]

TYPICAL_AMOUNTS = [
    350000,
    85000,
    15000,
    8500,
    3500,
    12000,
    16000,
    145000,
    25000,
    4500,
    4200,
    18500,
]


def generate_transactions(
    rows: int = 1_000_000,
    accounts: int = 10_000,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate reproducible synthetic USD transactions."""

    if rows < 1:
        raise ValueError("Rows must be positive.")

    if accounts < 1:
        raise ValueError("Accounts must be positive.")

    rng = np.random.default_rng(seed)

    category_indices = rng.choice(
        len(CATEGORIES),
        size=rows,
        p=PROBABILITIES,
    )

    category_values = np.array(CATEGORIES)
    merchant_values = np.array(MERCHANTS)

    is_credit = category_indices < 3

    typical_amounts = np.array(
        TYPICAL_AMOUNTS,
        dtype=np.int64,
    )[category_indices]

    variation = rng.lognormal(
        mean=0,
        sigma=0.65,
        size=rows,
    )

    amounts = np.clip(
        np.rint(typical_amounts * variation),
        100,
        10_000_000,
    ).astype(np.int64)

    signed_amounts = np.where(
        is_credit,
        amounts,
        -amounts,
    )

    seconds = rng.integers(
        0,
        1096 * 24 * 60 * 60,
        size=rows,
    )

    timestamps = (
        pd.Timestamp("2023-01-01")
        + pd.to_timedelta(seconds, unit="s")
    )

    return pd.DataFrame(
        {
            "transaction_id": np.arange(
                1,
                rows + 1,
                dtype=np.int64,
            ),
            "account_id": rng.integers(
                1,
                accounts + 1,
                size=rows,
            ),
            "posted_at": timestamps,
            "amount_cents": signed_amounts,
            "currency": "USD",
            "transaction_type": np.where(
                is_credit,
                "credit",
                "debit",
            ),
            "category": category_values[
                category_indices
            ],
            "merchant": merchant_values[
                category_indices
            ],
        }
    )


def build_statement_controls(
    transactions: pd.DataFrame,
) -> pd.DataFrame:
    """Produce account-level synthetic statement totals."""

    return (
        transactions.groupby(
            "account_id",
            as_index=False,
        )
        .agg(
            transaction_count=(
                "transaction_id",
                "size",
            ),
            net_amount_cents=(
                "amount_cents",
                "sum",
            ),
        )
    )


def inject_quality_defects(
    transactions: pd.DataFrame,
    per_rule: int = 2500,
    seed: int = 123,
) -> tuple[pd.DataFrame, np.ndarray]:
    """Inject four non-overlapping defect types."""

    if per_rule < 1:
        raise ValueError("per_rule must be positive.")

    if len(transactions) < per_rule * 4:
        raise ValueError(
            "Insufficient rows for defect injection."
        )

    rng = np.random.default_rng(seed)

    raw = transactions.reset_index(
        drop=True
    ).copy()

    selected = rng.choice(
        len(raw),
        size=per_rule * 4,
        replace=False,
    )

    invalid_currency = selected[:per_rule]

    zero_amount = selected[
        per_rule:per_rule * 2
    ]

    invalid_direction = selected[
        per_rule * 2:per_rule * 3
    ]

    duplicate_rows = selected[
        per_rule * 3:
    ]

    raw.loc[invalid_currency, "currency"] = "XXX"

    raw.loc[zero_amount, "amount_cents"] = 0

    raw.loc[
        invalid_direction,
        "amount_cents",
    ] *= -1

    duplicates = raw.iloc[
        duplicate_rows
    ].copy()

    raw = pd.concat(
        [raw, duplicates],
        ignore_index=True,
    )

    expected_bad_positions = np.concatenate(
        [
            invalid_currency,
            zero_amount,
            invalid_direction,
            np.arange(
                len(transactions),
                len(raw),
            ),
        ]
    )

    return raw, expected_bad_positions