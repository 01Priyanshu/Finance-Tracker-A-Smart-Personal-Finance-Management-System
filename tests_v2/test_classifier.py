import numpy as np
import pandas as pd
import pytest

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
from finance_v2.ledger import (
    generate_transactions,
)


@pytest.fixture
def classification_data():

    ledger = generate_transactions(
        rows=3000,
        accounts=100,
    )

    return build_classification_data(
        ledger,
        rows=3000,
    )


def test_classification_size(
    classification_data,
):

    assert len(classification_data) == 3000


def test_all_categories(
    classification_data,
):

    assert classification_data[
        "category"
    ].nunique() == 12


def test_description_completeness(
    classification_data,
):

    assert classification_data[
        "description"
    ].notna().all()


def test_reproducible_classification():

    ledger = generate_transactions(1000)

    first = build_classification_data(
        ledger,
        rows=1000,
    )

    second = build_classification_data(
        ledger,
        rows=1000,
    )

    pd.testing.assert_frame_equal(
        first,
        second,
    )


def test_ambiguous_descriptions(
    classification_data,
):

    assert classification_data[
        "ambiguous"
    ].any()


def test_merchant_disjoint_split(
    classification_data,
):

    train, validation, test = (
        split_by_merchant(
            classification_data
        )
    )

    train_groups = set(
        train["merchant_group"]
    )

    validation_groups = set(
        validation["merchant_group"]
    )

    test_groups = set(
        test["merchant_group"]
    )

    assert train_groups.isdisjoint(
        validation_groups
    )

    assert train_groups.isdisjoint(
        test_groups
    )

    assert validation_groups.isdisjoint(
        test_groups
    )


def test_split_preserves_rows(
    classification_data,
):

    train, validation, test = (
        split_by_merchant(
            classification_data
        )
    )

    assert (
        len(train)
        + len(validation)
        + len(test)
        == len(classification_data)
    )


def test_no_target_leakage():

    assert "category" not in MODEL_FEATURES

    assert "transaction_id" not in MODEL_FEATURES

    assert "merchant_group" not in MODEL_FEATURES

    assert "ambiguous" not in MODEL_FEATURES


def test_baseline_model(
    classification_data,
):

    model = build_baseline()

    model.fit(
        classification_data[
            STRUCTURED_FEATURES
        ],
        classification_data["category"],
    )

    predictions = model.predict(
        classification_data[
            STRUCTURED_FEATURES
        ].head(10)
    )

    assert len(predictions) == 10


def test_text_model(
    classification_data,
):

    model = build_text_classifier()

    model.fit(
        classification_data[MODEL_FEATURES],
        classification_data["category"],
    )

    probabilities = model.predict_proba(
        classification_data[
            MODEL_FEATURES
        ].head(10)
    )

    assert probabilities.shape == (10, 12)

    np.testing.assert_allclose(
        probabilities.sum(axis=1),
        1.0,
    )


def test_confidence_review():

    result = evaluate_threshold(
        truth=["a", "b", "c"],
        predictions=["a", "b", "a"],
        confidence=[0.99, 0.80, 0.30],
        threshold=0.70,
    )

    assert result[
        "automatically_classified"
    ] == 2

    assert result["manual_review"] == 1

    assert result["accepted_accuracy"] == 1.0


def test_empty_confidence_acceptance():

    result = evaluate_threshold(
        truth=["a"],
        predictions=["a"],
        confidence=[0.30],
        threshold=0.90,
    )

    assert result[
        "automatically_classified"
    ] == 0

    assert result[
        "accepted_accuracy"
    ] is None


def test_select_threshold():

    threshold = select_threshold(
        truth=["a", "b", "c", "d"],
        predictions=["a", "b", "c", "a"],
        confidence=[0.99, 0.90, 0.85, 0.40],
        target_accuracy=0.95,
    )

    assert threshold is not None

    assert threshold > 0.40


def test_threshold_not_achievable():

    result = select_threshold(
        truth=["a", "b"],
        predictions=["b", "a"],
        confidence=[0.90, 0.90],
    )

    assert result is None


def test_invalid_rows():

    with pytest.raises(ValueError):
        build_classification_data(
            generate_transactions(10),
            rows=0,
        )