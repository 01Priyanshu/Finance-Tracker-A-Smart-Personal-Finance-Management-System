import pandas as pd
import pytest

from finance_v2.ledger import (
    generate_transactions,
)
from finance_v2.query_benchmark import (
    pandas_workload,
)
from finance_v2.warehouse import (
    QUERIES,
    FinancialWarehouse,
)


@pytest.fixture
def dataset(tmp_path):

    df = generate_transactions(
        rows=5000,
        accounts=100,
    )

    path = tmp_path / "ledger.parquet"

    df.to_parquet(
        path,
        index=False,
    )

    return df, path


@pytest.fixture
def warehouse(dataset):

    _, path = dataset

    engine = FinancialWarehouse()

    engine.load_parquet(path)

    yield engine

    engine.close()


def test_warehouse_ingestion(dataset):

    _, path = dataset

    engine = FinancialWarehouse()

    try:
        assert engine.load_parquet(path) == 5000

    finally:
        engine.close()


@pytest.mark.parametrize(
    "workload",
    list(QUERIES),
)
def test_workload_equivalence(
    dataset,
    warehouse,
    workload,
):

    df, _ = dataset

    expected = pandas_workload(
        df,
        workload,
    )

    actual = warehouse.execute_workload(
        workload
    )

    pd.testing.assert_frame_equal(
        expected.reset_index(drop=True),
        actual.reset_index(drop=True),
        check_dtype=False,
        check_exact=True,
    )


def test_unknown_workload(warehouse):

    with pytest.raises(ValueError):
        warehouse.execute_workload(
            "unknown_query"
        )


def test_unknown_pandas_workload(dataset):

    df, _ = dataset

    with pytest.raises(ValueError):
        pandas_workload(
            df,
            "unknown_query",
        )


def test_missing_parquet(warehouse):

    with pytest.raises(FileNotFoundError):
        warehouse.load_parquet(
            "nonexistent.parquet"
        )


def test_snapshot_replacement(
    dataset,
    warehouse,
):

    _, path = dataset

    first = warehouse.load_parquet(path)

    second = warehouse.load_parquet(path)

    assert first == second == 5000


def test_persistent_warehouse(
    dataset,
    tmp_path,
):

    _, path = dataset

    database = str(
        tmp_path / "test.duckdb"
    )

    first = FinancialWarehouse(database)

    try:
        first.load_parquet(path)

        expected = first.execute_workload(
            "cash_flow_summary"
        )

    finally:
        first.close()

    second = FinancialWarehouse(database)

    try:
        actual = second.execute_workload(
            "cash_flow_summary"
        )

        pd.testing.assert_frame_equal(
            expected,
            actual,
        )

    finally:
        second.close()