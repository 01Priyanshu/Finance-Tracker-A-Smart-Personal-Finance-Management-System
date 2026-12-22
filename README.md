# LedgerLens V2

### Financial Intelligence, Risk Analytics & Decision Support Platform
![LedgerLens Financial Intelligence Dashboard](docs/ledgerlens/overview.png)
Developed by **Priyanshu Patra**

![Python](https://img.shields.io/badge/Python-3.12-blue)
![React](https://img.shields.io/badge/Frontend-React-61DAFB)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![DuckDB](https://img.shields.io/badge/Analytics-DuckDB-yellow)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1)
![Docker](https://img.shields.io/badge/Deployment-Docker-2496ED)
![Tests](https://img.shields.io/badge/Tests-111%20Passing-success)
![Release](https://img.shields.io/badge/Version-2.0.0-blue)

## Overview

LedgerLens is an end-to-end financial intelligence
platform designed to address transaction processing,
data integrity, financial reconciliation, operational
risk monitoring, expense classification and predictive
financial analytics.

The platform combines scalable data pipelines,
analytical databases, machine learning, statistical
risk scoring and interactive business intelligence
dashboards through a unified application.

It processes synthetic financial transactions across
10,000 simulated accounts and measures analytical
performance against reproducible baseline methods.

## Project evolution

The original Finance Tracker was developed as a
full-stack personal finance management application
during an internship project in 2024.

LedgerLens V2 is an independent subsequent upgrade
developed in December 2026, extending the original
project into a financial analytics and decision-support
platform.

The original MERN implementation remains preserved.

[Original project documentation](README.legacy.md)

## Business problems addressed

| Problem | Implemented solution |
|---|---|
| Inconsistent financial data | Rule-based validation and defect quarantine |
| Manual financial reconciliation | Account-level reconciliation and discrepancy reporting |
| Slow analytical workloads | DuckDB and columnar Parquet processing |
| Manual expense categorization | NLP-based transaction classification |
| Ineffective amount-only alerts | Contextual risk scoring and anomaly detection |
| Uncertain cash flow | Time-series forecasting and backtesting |
| Limited budget visibility | Account-category budget variance analytics |
| Fragmented reporting | Unified interactive financial intelligence dashboard |

## Benchmark highlights

All results below were measured using controlled
synthetic datasets and local benchmark workloads.

| Metric | Result |
|---|---:|
| Financial records processed | 1,002,500 |
| Validated transactions | 992,500 |
| Simulated financial accounts | 10,000 |
| Peak ETL benchmark throughput | 822,040 rows/sec |
| ETL processing time | 1.2195 seconds |
| Injected defect detection | 10,000/10,000 |
| Defect detection precision | 100% |
| Defect detection recall | 100% |
| Maximum analytical query speedup | 39.56x |
| Maximum query latency reduction | 97.47% |
| Classification dataset | 100,000 examples |
| Classification macro F1 | 89.12% |
| Selective classification coverage | 89.39% |
| Accepted classification accuracy | 95.8% |
| Anomaly recall at a fixed alert budget | 68.6% |
| Cash flow forecast WAPE | 4.32% |
| Concurrent simulated workers | 200 |
| Successful requests | 1,600/1,600 |
| Automated tests | 111 passing |

## System architecture

```mermaid
flowchart TD
    A[Synthetic Financial Transactions]
    B[ETL and Data Validation]
    C[Quarantined Records]
    D[Validated Parquet Datasets]
    E[Reconciliation Engine]
    F[DuckDB Analytical Warehouse]
    G[PostgreSQL Integration]
    H[NLP Classification]
    I[Contextual Risk Scoring]
    J[Forecasting and Budget Analytics]
    K[FastAPI Service]
    L[React Financial Dashboard]

    A --> B
    B --> C
    B --> D
    D --> E
    D --> F
    D --> G
    D --> H
    D --> I
    D --> J
    E --> K
    F --> K
    H --> K
    I --> K
    J --> K
    K --> L
```

## Financial data engineering

The ETL pipeline generates, validates and processes
synthetic financial transaction records.

Implemented controls include:

- Duplicate transaction detection
- Transaction identifier validation
- Currency validation
- Amount validation
- Transaction direction validation
- Timestamp validation
- Metadata validation
- Defect quarantine
- Account-level reconciliation

### Performance

- Processed 1,002,500 raw records.
- Detected all 10,000 deliberately injected defects.
- Reconciled all 10,000 accounts in the clean
  reference dataset.
- Identified discrepancies across 5,249 accounts
  in the processed, defect-injected dataset.

## Analytical warehouse

DuckDB and Parquet provide analytical processing
over 992,500 validated transaction records.

Five workloads were benchmarked against equivalent
Pandas implementations.

| Workload | Pandas | DuckDB | Speedup |
|---|---:|---:|---:|
| Cash flow summary | 11.15 ms | 4.28 ms | 2.61x |
| Monthly cash flow | 642.59 ms | 16.24 ms | 39.56x |
| Category expenses | 100.92 ms | 6.29 ms | 16.05x |
| Top spending accounts | 93.68 ms | 10.05 ms | 9.32x |
| Large transaction analysis | 21.86 ms | 5.43 ms | 4.03x |

All five benchmark workloads returned equivalent
analytical results.

PostgreSQL integration additionally demonstrates
relational database ingestion and verification.

## Machine learning intelligence

Transaction classification combines TF-IDF text
features with numerical transaction features and
logistic regression.

The evaluation uses merchant-disjoint training,
validation and testing partitions.

| Metric | Structured baseline | NLP model |
|---|---:|---:|
| Accuracy | 38.24% | 87.56% |
| Macro F1 | 42.09% | 89.12% |
| Weighted F1 | 34.37% | 87.79% |

The NLP model improved macro F1 by 111.74% relative
to the structured baseline.

A confidence-based review policy achieved:

- 89.39% automatic classification coverage.
- 95.8% accuracy among accepted predictions.
- Low-confidence transactions routed for manual review.

These measurements represent simulated transaction
classification, not measured employee productivity.

## Contextual risk monitoring

Three methods were evaluated on a chronological
holdout dataset containing 330,451 transactions and
3,000 injected anomalies.

| Metric | Amount baseline | Contextual scoring | Isolation Forest |
|---|---:|---:|---:|
| ROC AUC | 0.4731 | 0.9367 | 0.9323 |
| Average precision | 0.0150 | 0.5902 | 0.3684 |
| Detected anomalies | 106 | 2,058 | 1,970 |
| Recall | 3.53% | 68.60% | 65.67% |

Each method used the same 2% alert budget.

Contextual scoring detected approximately 19.4 times
more injected anomalies than the global amount
baseline, while reducing false-positive alerts by 30%.

The results do not establish real-world fraud
detection effectiveness.

## Financial planning and forecasting

The planning engine implements:

- Weekly cash flow aggregation
- Naive forecasting
- Moving-average forecasting
- Ridge regression forecasting
- Chronological model validation
- Historical forecast backtesting
- Budget variance analysis

The validation-selected Ridge forecasting model
achieved 4.3185% combined WAPE on the held-out
test period, representing a 13.83% error reduction
against the naive baseline.

The moving-average baseline achieved a lower test
error; Ridge was retained according to the
predefined validation-based selection procedure.

The budget engine analyzed 56,808 account-category
combinations in approximately 0.16 seconds.

## Financial intelligence dashboard

The React dashboard provides eight analytical
workspaces:

1. Executive overview
2. Transactions
3. Risk monitoring
4. Reconciliation
5. Budget intelligence
6. Cash flow forecasting
7. ML intelligence
8. Platform performance

Dashboard and benchmark documentation are available
in [docs/ledgerlens](docs/ledgerlens).

## API engineering and load testing

The FastAPI backend implements structured
request validation, bounded pagination, CSV export,
request identification, request size limits,
concurrency controls and security headers.

### Local load benchmark

| Metric | Result |
|---|---:|
| Concurrent workers | 200 |
| Analytical endpoints | 8 |
| Total requests | 1,600 |
| Successful requests | 1,600 |
| Failed requests | 0 |
| Request throughput | 124.47 req/sec |
| Median latency | 853.89 ms |
| P95 latency | 3,865.73 ms |
| P99 latency | 5,966.54 ms |

The benchmark validates response success under a
controlled local workload. Tail latency remains
an opportunity for further optimization.

## Technology stack

| Layer | Technologies |
|---|---|
| Data engineering | Python, Pandas, NumPy, PyArrow |
| Analytical processing | DuckDB, SQL, Parquet |
| Relational database | PostgreSQL, Psycopg |
| Machine learning | scikit-learn, TF-IDF, Logistic Regression, Isolation Forest |
| Predictive analytics | Ridge Regression, statistical backtesting |
| Backend | FastAPI, Uvicorn, Pydantic |
| Frontend | React, Vite, Recharts |
| Testing | Pytest, Ruff, HTTPX |
| Deployment | Docker, Docker Compose |
| Automation | GitHub Actions |

## Installation and deployment

### Prerequisites

- Python 3.12
- Docker and Docker Compose
- Git

### Clone the repository

```bash
git clone https://github.com/01Priyanshu/Finance-Tracker-A-Smart-Personal-Finance-Management-System.git

cd Finance-Tracker-A-Smart-Personal-Finance-Management-System
```

### Install Python dependencies

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements-v2.txt
```

### Generate demonstration artifacts

```bash
python -m finance_v2.bootstrap
```

This generates synthetic datasets, the analytical
warehouse, the classification model and benchmark
reports.

The core pipeline does not require PostgreSQL.
The optional PostgreSQL report is unavailable
until its benchmark is executed separately
against a configured demonstration database.

### Verify existing artifacts

```bash
python -m finance_v2.bootstrap --verify-only
```

### Start LedgerLens

```bash
docker compose -f compose.ledgerlens.yaml up --build -d
```

### Application endpoints

| Service | URL |
|---|---|
| Dashboard | http://127.0.0.1:8765/dashboard |
| API documentation | http://127.0.0.1:8765/docs |
| API health | http://127.0.0.1:8765/api/health |

### Stop the application

```bash
docker compose -f compose.ledgerlens.yaml down
```

## Testing and quality assurance

```bash
ruff check finance_v2/ tests_v2/

python -m pytest tests_v2/ -q
```

The project contains 111 automated tests covering
data processing, analytical queries, classification,
anomaly detection, forecasting, APIs and security
middleware.

GitHub Actions provides automated linting,
testing, container builds and application smoke tests.

The Docker runtime uses non-root execution and
read-only demonstration artifact mounts.

## Benchmark reproducibility

The complete core demonstration pipeline was
reproduced from a clean Git checkout in 33.51 seconds
using the existing test environment.

| Metric | Original run | Reproduced run |
|---|---:|---:|
| ETL throughput | 822,040 rows/sec | 644,050 rows/sec |
| Maximum SQL speedup | 39.56x | 35.76x |
| Defect detection recall | 100% | 100% |
| Classification macro F1 | 89.12% | 89.12% |
| Accepted prediction accuracy | 95.8% | 95.8% |
| Contextual anomaly detections | 2,058 | 2,058 |

Performance measurements depend on hardware,
runtime conditions and installed library versions.

### Benchmark evidence

- [Original benchmark reports](docs/ledgerlens/benchmarks)
- [Fresh-checkout reproduction reports](docs/ledgerlens/reproduction)

## Limitations

- All financial records and injected anomalies
  are synthetic.
- Results are not evidence of commercial
  deployment or actual financial savings.
- The application does not connect to live bank accounts.
- No production-grade identity management or
  multi-tenant authorization is implemented.
- The local API must not be publicly exposed
  with real financial data.
- Performance results vary across environments.
- Further dependency pinning and external
  validation would improve reproducibility.

## Author

**Priyanshu Patra**

MS Data Science, Analytics and Engineering

Arizona State University

- [GitHub](https://github.com/01Priyanshu)
- [LinkedIn](https://www.linkedin.com/in/priyanshu-patra-01gg/)
- [Portfolio](https://01priyanshu.github.io/Priyanshu-Patra/)

## Disclaimer

LedgerLens is an independent engineering and
educational demonstration using synthetic financial
data. It is not a live banking application or
financial advisory service.