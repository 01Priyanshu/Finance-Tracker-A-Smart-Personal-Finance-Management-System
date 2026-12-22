import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import httpx
import numpy as np

WORKLOADS = [
    ("GET", "/api/overview", None),
    ("GET", "/api/cash-flow", None),
    ("GET", "/api/categories", None),
    (
        "GET",
        "/api/transactions?limit=25",
        None,
    ),
    (
        "GET",
        "/api/reconciliation?limit=25",
        None,
    ),
    (
        "GET",
        "/api/anomalies?limit=25",
        None,
    ),
    (
        "GET",
        "/api/budgets?limit=25",
        None,
    ),
    (
        "POST",
        "/api/classify",
        {
            "description": (
                "monthly electricity bill"
            ),
            "amount_cents": -16500,
        },
    ),
]


def latency_metrics(
    values: list[float],
) -> dict:

    if not values:

        return {
            "mean_ms": None,
            "median_ms": None,
            "p95_ms": None,
            "p99_ms": None,
            "maximum_ms": None,
        }

    data = np.asarray(
        values,
        dtype=float,
    )

    return {
        "mean_ms": round(
            float(data.mean()),
            3,
        ),
        "median_ms": round(
            float(np.median(data)),
            3,
        ),
        "p95_ms": round(
            float(np.percentile(data, 95)),
            3,
        ),
        "p99_ms": round(
            float(np.percentile(data, 99)),
            3,
        ),
        "maximum_ms": round(
            float(data.max()),
            3,
        ),
    }


async def execute_request(
    client: httpx.AsyncClient,
    workload,
) -> dict:

    method, path, payload = workload

    start = perf_counter()

    try:

        options = (
            {"json": payload}
            if payload is not None
            else {}
        )

        response = await client.request(
            method,
            path,
            **options,
        )

        valid = False

        if response.status_code == 200:

            try:

                result = response.json()

                valid = isinstance(
                    result,
                    (list, dict),
                )

            except ValueError:

                valid = False

        return {
            "endpoint": path.split("?")[0],
            "status": str(
                response.status_code
            ),
            "success": (
                response.status_code == 200
                and valid
            ),
            "latency_ms": (
                perf_counter() - start
            ) * 1000,
        }

    except httpx.HTTPError as error:

        return {
            "endpoint": path.split("?")[0],
            "status": type(error).__name__,
            "success": False,
            "latency_ms": (
                perf_counter() - start
            ) * 1000,
        }


def summarize(
    results: list[dict],
    elapsed: float,
) -> dict:

    successful = [
        item for item in results
        if item["success"]
    ]

    failed = [
        item for item in results
        if not item["success"]
    ]

    endpoints = sorted(
        {
            item["endpoint"]
            for item in results
        }
    )

    per_endpoint = {}

    for endpoint in endpoints:

        records = [
            item for item in results
            if item["endpoint"] == endpoint
        ]

        successful_records = [
            item for item in records
            if item["success"]
        ]

        per_endpoint[endpoint] = {
            "requests": len(records),
            "successful": len(
                successful_records
            ),
            "success_rate_pct": round(
                len(successful_records)
                / max(len(records), 1)
                * 100,
                2,
            ),
            **latency_metrics(
                [
                    item["latency_ms"]
                    for item in successful_records
                ]
            ),
        }

    return {
        "total_requests": len(results),
        "successful_requests": len(successful),
        "failed_requests": len(failed),
        "success_rate_pct": round(
            len(successful)
            / max(len(results), 1)
            * 100,
            2,
        ),
        "total_runtime_seconds": round(
            elapsed,
            4,
        ),
        "requests_per_second": round(
            len(results)
            / max(elapsed, 1e-9),
            2,
        ),
        "successful_requests_per_second": round(
            len(successful)
            / max(elapsed, 1e-9),
            2,
        ),
        "status_counts": dict(
            Counter(
                item["status"]
                for item in results
            )
        ),
        "successful_request_latency": (
            latency_metrics(
                [
                    item["latency_ms"]
                    for item in successful
                ]
            )
        ),
        "per_endpoint": per_endpoint,
    }


async def run_load_benchmark(
    users: int,
    iterations: int,
    port: int = 8765,
) -> dict:

    if not 1 <= users <= 200:
        raise ValueError(
            "Users must be between 1 and 200."
        )

    if not 1 <= iterations <= 100:
        raise ValueError(
            "Iterations must be between 1 and 100."
        )

    base_url = (
        f"http://127.0.0.1:{port}"
    )

    limits = httpx.Limits(
        max_connections=users,
        max_keepalive_connections=min(
            users,
            50,
        ),
    )

    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=60.0,
        limits=limits,
        trust_env=False,
    ) as client:

        print(
            "Verifying endpoints and warming up..."
        )

        for workload in WORKLOADS:

            result = await execute_request(
                client,
                workload,
            )

            if not result["success"]:

                raise RuntimeError(
                    "Warm-up failed for "
                    f"{result['endpoint']}: "
                    f"{result['status']}"
                )

        print(
            f"Running {users} concurrent workers"
            f" with {iterations} requests each..."
        )

        async def worker(
            worker_id: int,
        ):

            worker_results = []

            for iteration in range(
                iterations
            ):

                workload = WORKLOADS[
                    (
                        worker_id
                        + iteration
                    ) % len(WORKLOADS)
                ]

                result = await execute_request(
                    client,
                    workload,
                )

                worker_results.append(
                    result
                )

            return worker_results

        start = perf_counter()

        batches = await asyncio.gather(
            *[
                worker(i)
                for i in range(users)
            ]
        )

        elapsed = perf_counter() - start

    results = [
        item
        for batch in batches
        for item in batch
    ]

    report = {
        "platform": "LedgerLens V2",
        "environment": "Local synthetic demonstration",
        "concurrent_workers": users,
        "requests_per_worker": iterations,
        "workload_count": len(WORKLOADS),
        **summarize(
            results,
            elapsed,
        ),
    }

    output_dir = Path(
        "reports/finance_v2"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = (
        output_dir
        / f"load_benchmark_{users}.json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(
        json.dumps(report, indent=2)
    )

    print(
        f"\nReport saved to: {output}"
    )

    return report


def main():

    parser = argparse.ArgumentParser(
        description=(
            "LedgerLens local API load test"
        )
    )

    parser.add_argument(
        "--users",
        type=int,
        default=25,
    )

    parser.add_argument(
        "--iterations",
        type=int,
        default=8,
    )

    parser.add_argument(
        "--port",
        type=int,
        default=8765,
    )

    args = parser.parse_args()

    asyncio.run(
        run_load_benchmark(
            users=args.users,
            iterations=args.iterations,
            port=args.port,
        )
    )


if __name__ == "__main__":
    main()