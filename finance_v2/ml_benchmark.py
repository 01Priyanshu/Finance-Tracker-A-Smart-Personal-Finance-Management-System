import argparse
import json
from pathlib import Path
from time import perf_counter

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from finance_v2.classification_data import (
    build_classification_data,
    split_by_merchant,
)
from finance_v2.classifier import (
    MODEL_FEATURES,
    STRUCTURED_FEATURES,
    build_baseline,
    build_text_classifier,
    evaluate_threshold,
    select_threshold,
)


def calculate_metrics(
    truth,
    predictions,
) -> dict:

    return {
        "accuracy": round(
            accuracy_score(
                truth,
                predictions,
            ),
            4,
        ),
        "macro_f1": round(
            f1_score(
                truth,
                predictions,
                average="macro",
                zero_division=0,
            ),
            4,
        ),
        "weighted_f1": round(
            f1_score(
                truth,
                predictions,
                average="weighted",
                zero_division=0,
            ),
            4,
        ),
    }


def run_ml_benchmark(
    rows: int = 100_000,
) -> dict:

    source = pd.read_parquet(
        "data/finance_v2/"
        "validated_transactions.parquet"
    )

    dataset = build_classification_data(
        source,
        rows=rows,
    )

    train, validation, test = (
        split_by_merchant(dataset)
    )

    train_merchants = set(
        train["merchant_group"]
    )

    validation_merchants = set(
        validation["merchant_group"]
    )

    test_merchants = set(
        test["merchant_group"]
    )

    assert train_merchants.isdisjoint(
        test_merchants
    )

    assert train_merchants.isdisjoint(
        validation_merchants
    )

    assert validation_merchants.isdisjoint(
        test_merchants
    )

    print("\nCLASSIFICATION DATASET")
    print(f"Training: {len(train):,}")
    print(
        f"Validation: {len(validation):,}"
    )
    print(f"Testing: {len(test):,}")

    print("\nTraining structured baseline...")

    baseline = build_baseline()

    start = perf_counter()

    baseline.fit(
        train[STRUCTURED_FEATURES],
        train["category"],
    )

    baseline_training = (
        perf_counter() - start
    )

    baseline_predictions = baseline.predict(
        test[STRUCTURED_FEATURES]
    )

    baseline_metrics = calculate_metrics(
        test["category"],
        baseline_predictions,
    )

    print("\nTraining text classifier...")

    model = build_text_classifier()

    start = perf_counter()

    model.fit(
        train[MODEL_FEATURES],
        train["category"],
    )

    model_training = (
        perf_counter() - start
    )

    validation_probabilities = (
        model.predict_proba(
            validation[MODEL_FEATURES]
        )
    )

    classes = model.classes_

    validation_predictions = classes[
        validation_probabilities.argmax(
            axis=1
        )
    ]

    threshold = select_threshold(
        validation["category"],
        validation_predictions,
        validation_probabilities.max(
            axis=1
        ),
        target_accuracy=0.95,
    )

    start = perf_counter()

    test_probabilities = (
        model.predict_proba(
            test[MODEL_FEATURES]
        )
    )

    inference_seconds = (
        perf_counter() - start
    )

    predictions = classes[
        test_probabilities.argmax(axis=1)
    ]

    confidence = (
        test_probabilities.max(axis=1)
    )

    model_metrics = calculate_metrics(
        test["category"],
        predictions,
    )

    baseline_f1 = baseline_metrics[
        "macro_f1"
    ]

    model_f1 = model_metrics["macro_f1"]

    relative_improvement = (
        (model_f1 - baseline_f1)
        / max(baseline_f1, 1e-9)
        * 100
    )

    review_metrics = evaluate_threshold(
        test["category"],
        predictions,
        confidence,
        threshold=(
            threshold
            if threshold is not None
            else 1.01
        ),
    )

    review_metrics[
        "validation_target_met"
    ] = threshold is not None

    review_metrics[
        "selected_threshold"
    ] = threshold

    ambiguous_mask = test[
        "ambiguous"
    ].to_numpy()

    ambiguous_accuracy = accuracy_score(
        test.loc[
            ambiguous_mask,
            "category",
        ],
        predictions[ambiguous_mask],
    ) if ambiguous_mask.any() else None

    report = {
        "dataset_type": (
            "Simulated transaction descriptions"
        ),
        "total_examples": len(dataset),
        "training_examples": len(train),
        "validation_examples": len(validation),
        "testing_examples": len(test),
        "classes": len(classes),
        "merchant_disjoint_split": True,
        "training_merchant_groups": len(
            train_merchants
        ),
        "testing_merchant_groups": len(
            test_merchants
        ),
        "baseline": {
            "model": "HistGradientBoosting",
            "features": STRUCTURED_FEATURES,
            "training_seconds": round(
                baseline_training, 4
            ),
            **baseline_metrics,
        },
        "text_model": {
            "model": "TF-IDF + Logistic Regression",
            "features": MODEL_FEATURES,
            "training_seconds": round(
                model_training, 4
            ),
            "inference_seconds": round(
                inference_seconds, 4
            ),
            "inference_rows_per_second": round(
                len(test)
                / max(inference_seconds, 1e-9),
                2,
            ),
            **model_metrics,
        },
        "macro_f1_improvement_pct": round(
            relative_improvement,
            2,
        ),
        "ambiguous_description_accuracy": (
            round(ambiguous_accuracy, 4)
            if ambiguous_accuracy is not None
            else None
        ),
        "manual_review_policy": review_metrics,
        "per_category_metrics": (
            classification_report(
                test["category"],
                predictions,
                labels=classes,
                output_dict=True,
                zero_division=0,
            )
        ),
        "confusion_matrix": (
            confusion_matrix(
                test["category"],
                predictions,
                labels=classes,
            ).tolist()
        ),
        "class_labels": classes.tolist(),
    }

    report_dir = Path(
        "reports/finance_v2"
    )

    model_dir = Path(
        "data/finance_v2/models"
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    model_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = report_dir / "ml_benchmark.json"

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    joblib.dump(
        {
            "model": model,
            "threshold": threshold,
            "features": MODEL_FEATURES,
        },
        model_dir / "transaction_classifier.joblib",
    )

    print("\nML BENCHMARK SUMMARY")
    print("=" * 50)

    print(
        json.dumps(
            {
                "baseline": report["baseline"],
                "text_model": report["text_model"],
                "macro_f1_improvement_pct": (
                    report[
                        "macro_f1_improvement_pct"
                    ]
                ),
                "manual_review_policy": (
                    review_metrics
                ),
            },
            indent=2,
        )
    )

    print(
        f"\nReport saved to: {output}"
    )

    return report


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--rows",
        type=int,
        default=100_000,
    )

    args = parser.parse_args()

    run_ml_benchmark(args.rows)


if __name__ == "__main__":
    main()