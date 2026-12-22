import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


class FinancialAnomalyDetector:
    """Context-aware financial transaction monitoring."""

    def __init__(self):

        self.category_profile = None
        self.global_median = None
        self.global_scale = None
        self.velocity_reference = None
        self.model = None

    @staticmethod
    def daily_velocity(
        transactions: pd.DataFrame,
    ) -> pd.Series:

        dates = (
            transactions["posted_at"]
            .dt.normalize()
        )

        return (
            transactions["transaction_id"]
            .groupby(
                [
                    transactions["account_id"],
                    dates,
                ]
            )
            .transform("size")
        )

    def fit(
        self,
        transactions: pd.DataFrame,
    ):

        if transactions.empty:
            raise ValueError(
                "Training data cannot be empty."
            )

        training = transactions.copy()

        training["log_amount"] = np.log1p(
            training["amount_cents"].abs()
        )

        profile = (
            training.groupby("category")[
                "log_amount"
            ]
            .agg(["median", "std"])
        )

        profile["std"] = (
            profile["std"]
            .fillna(0.25)
            .clip(lower=0.25)
        )

        self.category_profile = profile

        self.global_median = float(
            training["log_amount"].median()
        )

        self.global_scale = max(
            float(
                training["log_amount"]
                .std(ddof=0)
            ),
            0.25,
        )

        velocity = self.daily_velocity(
            training
        )

        self.velocity_reference = max(
            float(velocity.quantile(0.99)),
            1.0,
        )

        features = self.build_features(
            training
        )

        training_features = features.sample(
            n=min(50000, len(features)),
            random_state=42,
        )

        self.model = IsolationForest(
            n_estimators=100,
            max_samples=512,
            contamination="auto",
            random_state=42,
            n_jobs=-1,
        )

        self.model.fit(training_features)

        return self

    def build_features(
        self,
        transactions: pd.DataFrame,
    ) -> pd.DataFrame:

        if self.category_profile is None:
            raise ValueError(
                "Fit the detector first."
            )

        log_amount = np.log1p(
            transactions["amount_cents"].abs()
        )

        medians = (
            transactions["category"]
            .map(
                self.category_profile["median"]
            )
            .fillna(self.global_median)
        )

        scales = (
            transactions["category"]
            .map(
                self.category_profile["std"]
            )
            .fillna(self.global_scale)
        )

        amount_deviation = (
            (log_amount - medians)
            / scales
        )

        velocity = self.daily_velocity(
            transactions
        )

        return pd.DataFrame(
            {
                "amount_deviation": (
                    amount_deviation
                ),
                "absolute_deviation": (
                    amount_deviation.abs()
                ),
                "daily_velocity": (
                    velocity.astype(float)
                ),
                "velocity_ratio": (
                    velocity
                    / self.velocity_reference
                ),
            },
            index=transactions.index,
        )

    def score(
        self,
        transactions: pd.DataFrame,
    ) -> pd.DataFrame:

        if self.model is None:
            raise ValueError(
                "Fit the detector first."
            )

        features = self.build_features(
            transactions
        )

        amount_score = features[
            "absolute_deviation"
        ].to_numpy()

        velocity_score = (
            features["velocity_ratio"]
            .to_numpy()
            * 2
        )

        contextual_score = np.maximum(
            amount_score,
            velocity_score,
        )

        isolation_score = (
            -self.model.score_samples(
                features
            )
        )

        reasons = np.where(
            velocity_score > amount_score,
            "Elevated transaction velocity",
            np.where(
                features["amount_deviation"] > 0,
                "Unusually high category amount",
                "Unusually low category amount",
            ),
        )

        return pd.DataFrame(
            {
                "transaction_id": (
                    transactions["transaction_id"]
                ),
                "baseline_score": np.log1p(
                    transactions[
                        "amount_cents"
                    ].abs()
                ),
                "contextual_score": (
                    contextual_score
                ),
                "isolation_score": (
                    isolation_score
                ),
                "amount_deviation": (
                    features["amount_deviation"]
                ),
                "daily_velocity": (
                    features["daily_velocity"]
                ),
                "reason": reasons,
            },
            index=transactions.index,
        )


def inject_anomalies(
    transactions: pd.DataFrame,
    per_scenario: int = 1000,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.Series]:

    if per_scenario < 1:
        raise ValueError(
            "per_scenario must be positive."
        )

    if len(transactions) < per_scenario * 4:
        raise ValueError(
            "Insufficient test transactions."
        )

    rng = np.random.default_rng(seed)

    modified = transactions.reset_index(
        drop=True
    ).copy()

    scenarios = pd.Series(
        "normal",
        index=modified.index,
        dtype="string",
    )

    selected = rng.choice(
        len(modified),
        size=per_scenario * 3,
        replace=False,
    )

    high = selected[:per_scenario]

    low = selected[
        per_scenario:per_scenario * 2
    ]

    velocity = selected[
        per_scenario * 2:
    ]

    high_original = modified.loc[
        high,
        "amount_cents",
    ].to_numpy()

    high_multiplier = rng.uniform(
        3.0,
        6.0,
        size=per_scenario,
    )

    modified.loc[
        high,
        "amount_cents",
    ] = np.rint(
        high_original * high_multiplier
    ).astype(np.int64)

    scenarios.loc[high] = "high_amount"

    low_original = modified.loc[
        low,
        "amount_cents",
    ].to_numpy()

    low_multiplier = rng.uniform(
        0.07,
        0.20,
        size=per_scenario,
    )

    reduced = np.maximum(
        np.rint(
            np.abs(low_original)
            * low_multiplier
        ),
        1,
    ).astype(np.int64)

    modified.loc[
        low,
        "amount_cents",
    ] = reduced * np.sign(low_original)

    scenarios.loc[low] = "low_amount"

    available = modified.loc[
        ~modified.index.isin(selected)
    ].copy()

    available["date"] = (
        available["posted_at"]
        .dt.normalize()
    )

    targets = available.drop_duplicates(
        subset=["account_id", "date"]
    )

    groups = int(
        np.ceil(per_scenario / 10)
    )

    if len(targets) < groups:
        raise ValueError(
            "Insufficient account-day targets."
        )

    targets = targets.sample(
        n=groups,
        random_state=seed,
    )

    for offset, (_, target) in enumerate(
        targets.iterrows()
    ):

        batch = velocity[
            offset * 10:(offset + 1) * 10
        ]

        modified.loc[
            batch,
            "account_id",
        ] = target["account_id"]

        modified.loc[
            batch,
            "posted_at",
        ] = target["date"]

        scenarios.loc[batch] = (
            "velocity_burst"
        )

    return modified, scenarios