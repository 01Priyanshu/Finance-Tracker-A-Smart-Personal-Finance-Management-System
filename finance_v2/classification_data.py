import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

DESCRIPTION_PATTERNS = {
    "Salary": [
        "regular payroll deposit",
        "employer pay transfer",
        "monthly compensation",
        "direct deposit wages",
    ],
    "Freelance": [
        "contract payment received",
        "invoice settlement",
        "consulting fee deposit",
        "project service payment",
    ],
    "Other Income": [
        "incoming bank transfer",
        "refund amount received",
        "miscellaneous credit",
        "reimbursement deposit",
    ],
    "Groceries": [
        "fresh produce checkout",
        "food market purchase",
        "household essentials",
        "weekly supermarket order",
    ],
    "Transport": [
        "fuel station payment",
        "local transit fare",
        "vehicle service charge",
        "parking and travel",
    ],
    "Shopping": [
        "online merchandise order",
        "retail checkout",
        "clothing purchase",
        "household item order",
    ],
    "Utilities": [
        "monthly electricity bill",
        "water service payment",
        "internet connection charge",
        "residential energy bill",
    ],
    "Rent": [
        "monthly housing payment",
        "apartment lease charge",
        "residential property payment",
        "scheduled accommodation charge",
    ],
    "Healthcare": [
        "clinic service fee",
        "pharmacy checkout",
        "medical appointment payment",
        "prescription order",
    ],
    "Entertainment": [
        "digital media subscription",
        "cinema ticket purchase",
        "online streaming charge",
        "event admission fee",
    ],
    "Dining": [
        "restaurant card purchase",
        "prepared food checkout",
        "cafe order payment",
        "takeaway food delivery",
    ],
    "Insurance": [
        "monthly policy premium",
        "coverage renewal payment",
        "scheduled protection charge",
        "policy service fee",
    ],
}


AMBIGUOUS_PATTERNS = [
    "payment processed",
    "online transaction",
    "scheduled transfer",
    "recurring service charge",
    "card payment",
    "monthly account payment",
    "transaction completed",
]


def build_classification_data(
    transactions: pd.DataFrame,
    rows: int = 100_000,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate a controlled text classification workload."""

    if rows < 1:
        raise ValueError("Rows must be positive.")

    required = {
        "transaction_id",
        "category",
        "amount_cents",
    }

    if not required.issubset(
        transactions.columns
    ):
        raise ValueError(
            "Missing classification columns."
        )

    if transactions.empty:
        raise ValueError("Dataset is empty.")

    sampled = transactions.sample(
        n=min(rows, len(transactions)),
        random_state=seed,
    ).reset_index(drop=True)

    rng = np.random.default_rng(seed)

    merchant_groups = rng.integers(
        0,
        600,
        size=len(sampled),
    )

    ambiguous = rng.random(
        len(sampled)
    ) < 0.18

    descriptions = []

    for index, category in enumerate(
        sampled["category"]
    ):

        if category not in DESCRIPTION_PATTERNS:
            raise ValueError(
                f"Unsupported category: {category}"
            )

        if ambiguous[index]:
            pattern = rng.choice(
                AMBIGUOUS_PATTERNS
            )

        else:
            pattern = rng.choice(
                DESCRIPTION_PATTERNS[category]
            )

        merchant = merchant_groups[index]

        descriptions.append(
            f"vendor{merchant:04d} "
            f"{pattern}"
        )

    return pd.DataFrame(
        {
            "transaction_id": sampled[
                "transaction_id"
            ],
            "description": descriptions,
            "merchant_group": merchant_groups,
            "amount_log": np.log1p(
                sampled["amount_cents"].abs()
            ),
            "is_credit": (
                sampled["amount_cents"] > 0
            ).astype(int),
            "category": sampled["category"],
            "ambiguous": ambiguous,
        }
    )


def split_by_merchant(
    dataframe: pd.DataFrame,
    seed: int = 42,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    """Create merchant-disjoint train, validation and test sets."""

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.30,
        random_state=seed,
    )

    train_indices, holdout_indices = next(
        splitter.split(
            dataframe,
            groups=dataframe["merchant_group"],
        )
    )

    train = dataframe.iloc[
        train_indices
    ].copy()

    holdout = dataframe.iloc[
        holdout_indices
    ].copy()

    validation_splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.50,
        random_state=seed + 1,
    )

    validation_indices, test_indices = next(
        validation_splitter.split(
            holdout,
            groups=holdout["merchant_group"],
        )
    )

    validation = holdout.iloc[
        validation_indices
    ].copy()

    test = holdout.iloc[
        test_indices
    ].copy()

    return train, validation, test