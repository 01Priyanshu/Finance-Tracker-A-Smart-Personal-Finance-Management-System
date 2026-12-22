import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
)
from sklearn.feature_extraction.text import (
    TfidfVectorizer,
)
from sklearn.linear_model import (
    LogisticRegression,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

STRUCTURED_FEATURES = [
    "amount_log",
    "is_credit",
]

MODEL_FEATURES = [
    "description",
    "amount_log",
    "is_credit",
]


def build_baseline():
    """Structured transaction classification baseline."""

    return HistGradientBoostingClassifier(
        max_iter=100,
        random_state=42,
    )


def build_text_classifier():
    """Combine transaction descriptions and numeric features."""

    preprocessing = ColumnTransformer(
        transformers=[
            (
                "text",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=3,
                    max_features=20000,
                    sublinear_tf=True,
                ),
                "description",
            ),
            (
                "numeric",
                StandardScaler(),
                STRUCTURED_FEATURES,
            ),
        ],
    )

    return Pipeline(
        [
            (
                "preprocess",
                preprocessing,
            ),
            (
                "classifier",
                LogisticRegression(
                    max_iter=500,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )


def evaluate_threshold(
    truth,
    predictions,
    confidence,
    threshold: float,
) -> dict:
    """Evaluate selective classification performance."""

    truth = np.asarray(truth)

    predictions = np.asarray(predictions)

    confidence = np.asarray(confidence)

    if not (
        len(truth)
        == len(predictions)
        == len(confidence)
    ):
        raise ValueError(
            "Input lengths must match."
        )

    accepted = confidence >= threshold

    accepted_count = int(accepted.sum())

    total = len(truth)

    accepted_accuracy = (
        float(
            (
                truth[accepted]
                == predictions[accepted]
            ).mean()
        )
        if accepted_count
        else None
    )

    return {
        "threshold": float(threshold),
        "total_transactions": total,
        "automatically_classified": accepted_count,
        "manual_review": (
            total - accepted_count
        ),
        "coverage": round(
            accepted_count / max(total, 1),
            4,
        ),
        "accepted_accuracy": (
            round(accepted_accuracy, 4)
            if accepted_accuracy is not None
            else None
        ),
    }


def select_threshold(
    truth,
    predictions,
    confidence,
    target_accuracy: float = 0.95,
) -> float | None:
    """Choose the highest-coverage valid threshold."""

    thresholds = [
        0.0,
        0.3,
        0.4,
        0.5,
        0.6,
        0.7,
        0.8,
        0.85,
        0.9,
        0.95,
        0.98,
        0.99,
    ]

    candidates = []

    for threshold in thresholds:

        metrics = evaluate_threshold(
            truth,
            predictions,
            confidence,
            threshold,
        )

        accuracy = metrics[
            "accepted_accuracy"
        ]

        if (
            accuracy is not None
            and accuracy >= target_accuracy
            and metrics["coverage"] >= 0.20
        ):
            candidates.append(metrics)

    if not candidates:
        return None

    best = max(
        candidates,
        key=lambda item: item["coverage"],
    )

    return best["threshold"]