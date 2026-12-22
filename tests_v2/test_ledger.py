import numpy as np
import pandas as pd
import pytest

from finance_v2.ledger import (
    build_statement_controls,
    generate_transactions,
    inject_quality_defects,
)
from finance_v2.quality import (
    reconcile_accounts,
    validate_transactions,
)


@pytest.fixture
def transactions():
    return generate_transactions(
        rows=1000,
        accounts=100,
    )


def test_transaction_count(transactions):
    assert len(transactions) == 1000


def test_unique_transaction_ids(transactions):
    assert transactions[
        "transaction_id"
    ].is_unique


def test_integer_financial_amounts(transactions):
    assert pd.api.types.is_integer_dtype(
        transactions["amount_cents"]
    )


def test_credit_direction(transactions):
    credits = transactions[
        transactions[
            "transaction_type"
        ] == "credit"
    ]

    assert (
        credits["amount_cents"] > 0
    ).all()


def test_debit_direction(transactions):
    debits = transactions[
        transactions[
            "transaction_type"
        ] == "debit"
    ]

    assert (
        debits["amount_cents"] < 0
    ).all()


def test_reproducible_data():
    first = generate_transactions(100)
    second = generate_transactions(100)

    pd.testing.assert_frame_equal(
        first,
        second,
    )


@pytest.mark.parametrize(
    "rows,accounts",
    [(0, 100), (100, 0), (-1, 100)],
)
def test_invalid_generator_arguments(
    rows,
    accounts,
):
    with pytest.raises(ValueError):
        generate_transactions(
            rows=rows,
            accounts=accounts,
        )


def test_clean_validation(transactions):
    result = validate_transactions(
        transactions
    )

    assert len(result["accepted"]) == 1000

    assert len(result["rejected"]) == 0


def test_duplicate_transaction(transactions):
    raw = pd.concat(
        [
            transactions,
            transactions.iloc[:1],
        ],
        ignore_index=True,
    )

    result = validate_transactions(raw)

    assert len(result["rejected"]) == 1

    assert result["report"]["rule_counts"][
        "duplicate_transaction"
    ] == 1


def test_conflicting_transaction_id(
    transactions,
):
    conflicting = transactions.iloc[:1].copy()

    conflicting["amount_cents"] *= 2

    raw = pd.concat(
        [transactions, conflicting],
        ignore_index=True,
    )

    result = validate_transactions(raw)

    assert len(result["rejected"]) == 2


def test_invalid_currency(transactions):
    transactions.loc[0, "currency"] = "XXX"

    result = validate_transactions(
        transactions
    )

    assert len(result["rejected"]) == 1


def test_zero_amount(transactions):
    transactions.loc[0, "amount_cents"] = 0

    result = validate_transactions(
        transactions
    )

    assert len(result["rejected"]) == 1


def test_invalid_direction(transactions):
    transactions.loc[0, "amount_cents"] *= -1

    result = validate_transactions(
        transactions
    )

    assert len(result["rejected"]) == 1


def test_missing_column(transactions):
    raw = transactions.drop(
        columns=["transaction_id"]
    )

    with pytest.raises(ValueError):
        validate_transactions(raw)


def test_invalid_dtype(transactions):
    transactions["amount_cents"] = (
        transactions["amount_cents"]
        .astype(float)
    )

    with pytest.raises(ValueError):
        validate_transactions(transactions)


def test_controlled_defect_detection(
    transactions,
):
    raw, expected = inject_quality_defects(
        transactions,
        per_rule=20,
    )

    result = validate_transactions(raw)

    actual = (
        result["rejected"]
        .index.to_numpy()
    )

    np.testing.assert_array_equal(
        np.sort(expected),
        np.sort(actual),
    )


def test_clean_reconciliation(transactions):
    controls = build_statement_controls(
        transactions
    )

    result = reconcile_accounts(
        transactions,
        controls,
    )

    assert result["reconciled"].all()


def test_missing_transaction_reconciliation(
    transactions,
):
    controls = build_statement_controls(
        transactions
    )

    incomplete = transactions.iloc[1:]

    result = reconcile_accounts(
        incomplete,
        controls,
    )

    assert (~result["reconciled"]).any()


def test_reconciliation_exact_cents(
    transactions,
):
    controls = build_statement_controls(
        transactions
    )

    transactions.loc[0, "amount_cents"] += 1

    result = reconcile_accounts(
        transactions,
        controls,
    )

    assert result[
        "amount_difference_cents"
    ].abs().sum() == 1


def test_parquet_roundtrip(
    transactions,
    tmp_path,
):
    path = tmp_path / "transactions.parquet"

    transactions.to_parquet(
        path,
        index=False,
    )

    restored = pd.read_parquet(path)

    pd.testing.assert_frame_equal(
        transactions,
        restored,
    )