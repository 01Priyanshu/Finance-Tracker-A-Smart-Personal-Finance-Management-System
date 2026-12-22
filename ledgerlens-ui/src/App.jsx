import React, {
  useState,
  useEffect,
} from "react";

import {
  LayoutDashboard,
  Receipt,
  ShieldAlert,
  Scale,
  Wallet,
  TrendingUp,
  BrainCircuit,
  Server,
  Activity,
  ArrowUpRight,
  ArrowDownLeft,
  Database,
  Users,
  RefreshCw,
  Download,
  ChevronLeft,
  ChevronRight,
  Menu,
  X,
  Search,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  LineChart,
  Line,
} from "recharts";


const NAVIGATION = [
  {
    id: "overview",
    label: "Executive overview",
    icon: LayoutDashboard,
  },
  {
    id: "transactions",
    label: "Transactions",
    icon: Receipt,
  },
  {
    id: "risk",
    label: "Risk monitoring",
    icon: ShieldAlert,
  },
  {
    id: "reconciliation",
    label: "Reconciliation",
    icon: Scale,
  },
  {
    id: "budgets",
    label: "Budget intelligence",
    icon: Wallet,
  },
  {
    id: "forecast",
    label: "Cash flow forecasting",
    icon: TrendingUp,
  },
  {
    id: "models",
    label: "ML intelligence",
    icon: BrainCircuit,
  },
  {
    id: "platform",
    label: "Platform performance",
    icon: Server,
  },
];


const CATEGORIES = [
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
];


const money = (cents) =>
  Number.isFinite(Number(cents)) && cents !== null
    ? new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
      }).format(Number(cents) / 100)
    : "—";


const compactMoney = (cents) =>
  cents == null
    ? "—"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        notation: "compact",
        maximumFractionDigits: 2,
      }).format(Number(cents) / 100);


const count = (value) =>
  value == null
    ? "—"
    : Number(value).toLocaleString("en-US");


const percent = (value) =>
  value == null
    ? "—"
    : `${(Number(value) * 100).toFixed(2)}%`;


const formatDate = (value) =>
  value ? String(value).slice(0, 10) : "—";


async function request(path, options = {}) {
  const response = await fetch(path, options);

  if (!response.ok) {
    let message = `Request failed (${response.status})`;

    try {
      const error = await response.json();

      if (typeof error.detail === "string") {
        message = error.detail;
      }
    } catch {
      // Keep the HTTP status message.
    }

    throw new Error(message);
  }

  return response.json();
}


function useApi(path) {
  const [state, setState] = useState({
    data: null,
    loading: true,
    error: null,
  });

  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    setState({
      data: null,
      loading: true,
      error: null,
    });

    request(path, {
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) {
          setState({
            data,
            loading: false,
            error: null,
          });
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setState({
            data: null,
            loading: false,
            error: error.message,
          });
        }
      });

    return () => controller.abort();
  }, [path, revision]);

  return {
    ...state,
    refresh: () => setRevision((value) => value + 1),
  };
}


function DataState({ resource, children }) {
  if (resource.loading) {
    return (
      <div className="loading">
        <RefreshCw className="spin" size={20} />
        Loading financial data...
      </div>
    );
  }

  if (resource.error) {
    return (
      <div className="error-box">
        <AlertCircle size={20} />
        <div>
          <strong>Unable to load data</strong>
          <p>{resource.error}</p>
        </div>
        <button className="button"
                onClick={resource.refresh}>
          Retry
        </button>
      </div>
    );
  }

  return children(resource.data);
}


function PageTitle({ title, description, children }) {
  return (
    <section className="page-heading">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {children}
    </section>
  );
}


function Panel({ title, subtitle, children }) {
  return (
    <section className="panel">
      <header className="panel-heading">
        <h2>{title}</h2>
        {subtitle && <p>{subtitle}</p>}
      </header>
      {children}
    </section>
  );
}


function Metric({
  label,
  value,
  detail,
  icon: Icon = Activity,
  tone = "blue",
}) {
  return (
    <article className="metric">
      <div className="metric-top">
        <span>{label}</span>
        <div className={`metric-icon ${tone}`}>
          <Icon size={19} />
        </div>
      </div>
      <strong className="metric-value">{value}</strong>
      <div className="metric-detail">{detail}</div>
    </article>
  );
}


function Badge({ value }) {
  return (
    <span className={`badge ${value}`}>
      {String(value).replaceAll("_", " ")}
    </span>
  );
}


function DataTable({ rows, columns }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key}>
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map((column) => (
                <td key={column.key}>
                  {column.render
                    ? column.render(row[column.key], row)
                    : row[column.key] ?? "—"}
                </td>
              ))}
            </tr>
          ))}

          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length}
                  className="empty">
                No matching records.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}


function Pagination({
  offset,
  limit,
  hasMore,
  setOffset,
}) {
  return (
    <div className="pagination">
      <span>Offset {count(offset)} · {limit} per page</span>

      <button
        className="button"
        disabled={offset === 0}
        onClick={() =>
          setOffset(Math.max(0, offset - limit))
        }
      >
        <ChevronLeft size={16} />
        Previous
      </button>

      <button
        className="button"
        disabled={!hasMore}
        onClick={() => setOffset(offset + limit)}
      >
        Next
        <ChevronRight size={16} />
      </button>
    </div>
  );
}


function Overview() {
  const overview = useApi("/api/overview");
  const cashFlow = useApi("/api/cash-flow");
  const categories = useApi("/api/categories");
  const etl = useApi("/api/reports/etl");

  return (
    <>
      <PageTitle
        title="Executive overview"
        description="Financial performance and operational intelligence."
      >
        <button
          className="button"
          onClick={() => {
            overview.refresh();
            cashFlow.refresh();
            categories.refresh();
            etl.refresh();
          }}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </PageTitle>

      <DataState resource={overview}>
        {(data) => (
          <>
            <div className="period-note">
              Historical analysis period:
              {" "}
              {formatDate(data.period_start)}
              {" — "}
              {formatDate(data.period_end)}
            </div>

            <div className="metrics-grid">
              <Metric
                label="Total income"
                value={compactMoney(data.income_cents)}
                detail={money(data.income_cents)}
                icon={ArrowDownLeft}
                tone="green"
              />
              <Metric
                label="Total expenses"
                value={compactMoney(data.expense_cents)}
                detail={money(data.expense_cents)}
                icon={ArrowUpRight}
                tone="orange"
              />
              <Metric
                label="Net cash flow"
                value={compactMoney(data.net_cents)}
                detail="Income less expenses"
                icon={TrendingUp}
              />
              <Metric
                label="Financial accounts"
                value={count(data.total_accounts)}
                detail={`${count(data.total_transactions)} validated transactions`}
                icon={Users}
              />
            </div>
          </>
        )}
      </DataState>

      <div className="chart-grid">
        <Panel
          title="Cash flow trends"
          subtitle="Monthly income and expenses"
        >
          <DataState resource={cashFlow}>
            {(data) => (
              <ResponsiveContainer width="100%" height={330}>
                <AreaChart data={data}>
                  <CartesianGrid strokeDasharray="3 3"
                                 vertical={false} />
                  <XAxis dataKey="month"
                         minTickGap={28}
                         tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={compactMoney}
                         tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(value) => money(value)} />
                  <Legend />
                  <Area
                    type="monotone"
                    dataKey="income_cents"
                    name="Income"
                    stroke="#2563eb"
                    fill="#dbeafe"
                    strokeWidth={2}
                  />
                  <Area
                    type="monotone"
                    dataKey="expense_cents"
                    name="Expenses"
                    stroke="#d97706"
                    fill="#fef3c7"
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </DataState>
        </Panel>

        <Panel
          title="Expense distribution"
          subtitle="Total expenditure by category"
        >
          <DataState resource={categories}>
            {(data) => (
              <ResponsiveContainer width="100%" height={330}>
                <BarChart data={data} layout="vertical">
                  <CartesianGrid horizontal={false}
                                 strokeDasharray="3 3" />
                  <XAxis type="number"
                         tickFormatter={compactMoney}
                         tick={{ fontSize: 11 }} />
                  <YAxis type="category"
                         dataKey="category"
                         width={100}
                         tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(value) => money(value)} />
                  <Bar
                    dataKey="expense_cents"
                    name="Expenses"
                    fill="#3974cd"
                    radius={[0, 5, 5, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </DataState>
        </Panel>
      </div>

      <Panel title="Data integrity and operational controls">
        <DataState resource={etl}>
          {(data) => (
            <div className="metrics-grid nested">
              <Metric
                label="Records processed"
                value={count(data.raw_rows)}
                detail={`${data.total_etl_seconds}s benchmark ETL`}
                icon={Database}
              />
              <Metric
                label="Quarantined defects"
                value={count(data.data_quality.rejected_rows)}
                detail="Controlled quality benchmark"
                icon={ShieldAlert}
                tone="orange"
              />
              <Metric
                label="Accounts reconciled"
                value={count(
                  data.reconciliation.processed_accounts_reconciled
                )}
                detail="After defect quarantine"
                icon={CheckCircle2}
                tone="green"
              />
              <Metric
                label="Absolute discrepancies"
                value={compactMoney(
                  data.reconciliation.absolute_difference_cents
                )}
                detail="Synthetic account-level differences"
                icon={Scale}
                tone="orange"
              />
            </div>
          )}
        </DataState>
      </Panel>
    </>
  );
}


function Transactions() {
  const [draft, setDraft] = useState({});
  const [filters, setFilters] = useState({});
  const [offset, setOffset] = useState(0);

  const limit = 25;

  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  Object.entries(filters).forEach(([key, value]) => {
    if (value) params.set(key, value);
  });

  const resource = useApi(
    `/api/transactions?${params}`
  );

  const exportParams = new URLSearchParams({
    limit: "1000",
  });

  if (filters.category) {
    exportParams.set("category", filters.category);
  }

  function update(key, value) {
    setDraft((previous) => ({
      ...previous,
      [key]: value,
    }));
  }

  const columns = [
    { key: "transaction_id", label: "Transaction ID" },
    { key: "account_id", label: "Account" },
    {
      key: "posted_at",
      label: "Date",
      render: formatDate,
    },
    { key: "merchant", label: "Merchant" },
    { key: "category", label: "Category" },
    {
      key: "transaction_type",
      label: "Type",
      render: (value) => <Badge value={value} />,
    },
    {
      key: "amount_cents",
      label: "Amount",
      render: (value) => (
        <span className={value > 0 ? "positive" : "negative"}>
          {money(value)}
        </span>
      ),
    },
  ];

  return (
    <>
      <PageTitle
        title="Transaction intelligence"
        description="Search and inspect validated financial records."
      >
        <a className="button primary"
           href={`/api/transactions/export?${exportParams}`}
           download>
          <Download size={16} />
          Export latest 1,000 by category
        </a>
      </PageTitle>

      <Panel title="Transaction filters">
        <form
          className="filters"
          onSubmit={(event) => {
            event.preventDefault();
            setOffset(0);
            setFilters({ ...draft });
          }}
        >
          <label>
            Merchant
            <input
              placeholder="Search merchant"
              value={draft.search || ""}
              onChange={(e) =>
                update("search", e.target.value)
              }
            />
          </label>

          <label>
            Category
            <select
              value={draft.category || ""}
              onChange={(e) =>
                update("category", e.target.value)
              }
            >
              <option value="">All categories</option>
              {CATEGORIES.map((category) => (
                <option key={category}>
                  {category}
                </option>
              ))}
            </select>
          </label>

          <label>
            Transaction type
            <select
              value={draft.transaction_type || ""}
              onChange={(e) =>
                update("transaction_type", e.target.value)
              }
            >
              <option value="">All transactions</option>
              <option value="credit">Credit</option>
              <option value="debit">Debit</option>
            </select>
          </label>

          <label>
            Account ID
            <input
              type="number"
              min="1"
              value={draft.account_id || ""}
              onChange={(e) =>
                update("account_id", e.target.value)
              }
            />
          </label>

          <label>
            Start date
            <input
              type="date"
              value={draft.start_date || ""}
              onChange={(e) =>
                update("start_date", e.target.value)
              }
            />
          </label>

          <label>
            End date
            <input
              type="date"
              value={draft.end_date || ""}
              onChange={(e) =>
                update("end_date", e.target.value)
              }
            />
          </label>

          <div className="filter-actions">
            <button className="button primary">
              <Search size={16} />
              Apply filters
            </button>

            <button
              type="button"
              className="button"
              onClick={() => {
                setDraft({});
                setFilters({});
                setOffset(0);
              }}
            >
              Reset
            </button>
          </div>
        </form>
      </Panel>

      <Panel title="Validated transactions">
        <DataState resource={resource}>
          {(data) => (
            <>
              <DataTable
                rows={data.items}
                columns={columns}
              />
              <Pagination
                offset={offset}
                limit={limit}
                hasMore={data.has_more}
                setOffset={setOffset}
              />
            </>
          )}
        </DataState>
      </Panel>
    </>
  );
}


function ExceptionPage({ type }) {
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState("");

  const limit = 25;

  const configs = {
    risk: {
      title: "Risk monitoring",
      description:
        "Ranked transaction anomalies from controlled evaluation.",
      endpoint: "/api/anomalies",
      report: "anomalies",
      table: "Transaction review queue",
      columns: [
        { key: "transaction_id", label: "Transaction" },
        { key: "account_id", label: "Account" },
        {
          key: "posted_at",
          label: "Date",
          render: formatDate,
        },
        { key: "category", label: "Category" },
        {
          key: "amount_cents",
          label: "Amount",
          render: money,
        },
        {
          key: "anomaly_score",
          label: "Risk score",
          render: (value) => Number(value).toFixed(2),
        },
        { key: "anomaly_reason", label: "Review reason" },
      ],
    },

    reconciliation: {
      title: "Reconciliation center",
      description:
        "Review unresolved discrepancies against synthetic statement controls.",
      endpoint: "/api/reconciliation",
      report: "etl",
      table: "Unresolved account discrepancies",
      columns: [
        { key: "account_id", label: "Account" },
        { key: "expected_count", label: "Expected records" },
        { key: "actual_count", label: "Actual records" },
        {
          key: "expected_amount_cents",
          label: "Expected value",
          render: money,
        },
        {
          key: "actual_amount_cents",
          label: "Actual value",
          render: money,
        },
        {
          key: "amount_difference_cents",
          label: "Difference",
          render: money,
        },
      ],
    },

    budgets: {
      title: "Budget intelligence",
      description:
        "Account-level spending variance against simulated budgets.",
      endpoint: "/api/budgets",
      report: "planning",
      table: "Budget variance details",
      columns: [
        { key: "account_id", label: "Account" },
        { key: "category", label: "Category" },
        {
          key: "budget_cents",
          label: "Budget",
          render: money,
        },
        {
          key: "actual_cents",
          label: "Actual",
          render: money,
        },
        {
          key: "variance_cents",
          label: "Variance",
          render: money,
        },
        {
          key: "status",
          label: "Status",
          render: (value) => <Badge value={value} />,
        },
      ],
    },
  };

  const config = configs[type];

  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });

  if (type === "budgets" && status) {
    params.set("status", status);
  }

  const rows = useApi(
    `${config.endpoint}?${params}`
  );

  const report = useApi(
    `/api/reports/${config.report}`
  );

  function renderMetrics(data) {
    if (type === "risk") {
      const risk = data.results.contextual_risk_scoring;

      return [
        [
          "Alerts generated",
          count(risk.alerts_generated),
          "Fixed 2% evaluation budget",
        ],
        [
          "Anomalies detected",
          count(risk.true_positives),
          "Controlled injected anomalies",
        ],
        [
          "Detection recall",
          percent(risk.recall_at_alert_budget),
          "Synthetic holdout evaluation",
        ],
        [
          "Alert precision",
          percent(risk.precision_at_alert_budget),
          "Not confirmed fraud detection",
        ],
      ];
    }

    if (type === "reconciliation") {
      const result = data.reconciliation;

      return [
        [
          "Accounts reconciled",
          count(result.processed_accounts_reconciled),
          "After validation",
        ],
        [
          "Accounts requiring review",
          count(result.accounts_with_discrepancies),
          "Unresolved exceptions",
        ],
        [
          "Absolute discrepancy",
          compactMoney(result.absolute_difference_cents),
          "Across simulated accounts",
        ],
        [
          "Clean control accounts",
          count(result.clean_accounts_reconciled),
          "Pre-injection control benchmark",
        ],
      ];
    }

    const budget = data.budget_analysis;

    return [
      [
        "Allocated budget",
        compactMoney(budget.total_budget_cents),
        budget.target_month,
      ],
      [
        "Actual expenses",
        compactMoney(budget.total_actual_cents),
        budget.target_month,
      ],
      [
        "Gross overruns",
        compactMoney(budget.gross_budget_overrun_cents),
        "Over-budget combinations",
      ],
      [
        "Unbudgeted expenses",
        compactMoney(budget.unbudgeted_expense_cents),
        "No historical allocation",
      ],
    ];
  }

  return (
    <>
      <PageTitle
        title={config.title}
        description={config.description}
      />

      <DataState resource={report}>
        {(data) => (
          <div className="metrics-grid">
            {renderMetrics(data).map(
              ([label, value, detail]) => (
                <Metric
                  key={label}
                  label={label}
                  value={value}
                  detail={detail}
                />
              )
            )}
          </div>
        )}
      </DataState>

      <Panel
        title={config.table}
        subtitle="Read-only analytical review"
      >
        {type === "budgets" && (
          <div className="table-controls">
            <select
              aria-label="Budget status"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All statuses</option>
              <option value="over_budget">Over budget</option>
              <option value="within_budget">Within budget</option>
              <option value="unbudgeted_expense">
                Unbudgeted expense
              </option>
            </select>
          </div>
        )}

        <DataState resource={rows}>
          {(data) => (
            <>
              <DataTable
                rows={data}
                columns={config.columns}
              />

              <Pagination
                offset={offset}
                limit={limit}
                hasMore={data.length === limit}
                setOffset={setOffset}
              />
            </>
          )}
        </DataState>
      </Panel>
    </>
  );
}


function Forecast() {
  const resource = useApi("/api/forecast");

  return (
    <>
      <PageTitle
        title="Cash flow forecasting"
        description="Historical backtesting and weekly forecast evaluation."
      />

      <DataState resource={resource}>
        {(data) => (
          <>
            <div className="metrics-grid">
              <Metric
                label="Selected method"
                value={data.selected_method}
                detail="Selected on validation data"
              />

              <Metric
                label="Forecast error"
                value={`${data.test_metrics[
                  data.selected_method
                ].combined_wape_pct.toFixed(2)}%`}
                detail="Held-out combined WAPE"
              />

              <Metric
                label="Forecast net cash flow"
                value={compactMoney(
                  data.next_week_forecast.net_cents
                )}
                detail={`Historical week ending ${data.next_week_forecast.week_ending}`}
              />

              <Metric
                label="Backtest observations"
                value={count(data.backtest.length)}
                detail="Weekly forecast evaluation"
              />
            </div>

            <Panel
              title="Actual vs. forecast cash flow"
              subtitle="Chronological held-out evaluation"
            >
              <ResponsiveContainer width="100%" height={370}>
                <LineChart data={data.backtest}>
                  <CartesianGrid strokeDasharray="3 3"
                                 vertical={false} />
                  <XAxis
                    dataKey="date"
                    tickFormatter={formatDate}
                    minTickGap={40}
                    tick={{ fontSize: 11 }}
                  />
                  <YAxis
                    tickFormatter={compactMoney}
                    tick={{ fontSize: 11 }}
                  />
                  <Tooltip
                    formatter={(value) => money(value)}
                    labelFormatter={formatDate}
                  />
                  <Legend />

                  <Line
                    dataKey="actual_net_cents"
                    name="Actual"
                    stroke="#2563eb"
                    strokeWidth={2}
                    dot={false}
                  />

                  <Line
                    dataKey="predicted_net_cents"
                    name="Forecast"
                    stroke="#d97706"
                    strokeDasharray="5 3"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </Panel>

            <Panel title="Forecasting model comparison">
              <DataTable
                rows={Object.entries(data.test_metrics).map(
                  ([method, metrics]) => ({
                    method,
                    ...metrics,
                  })
                )}
                columns={[
                  { key: "method", label: "Method" },
                  {
                    key: "forecast_weeks",
                    label: "Test weeks",
                  },
                  {
                    key: "combined_wape_pct",
                    label: "WAPE (%)",
                  },
                  {
                    key: "net_cash_flow_mae_dollars",
                    label: "Net cash flow MAE ($)",
                    render: count,
                  },
                ]}
              />
            </Panel>
          </>
        )}
      </DataState>
    </>
  );
}


function Models() {
  const report = useApi(
    "/api/reports/classification"
  );

  const [description, setDescription] = useState(
    "Monthly electricity bill"
  );

  const [amount, setAmount] = useState("-165");

  const [prediction, setPrediction] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function classify(event) {
    event.preventDefault();

    setBusy(true);
    setError("");
    setPrediction(null);

    try {
      const cents = Math.round(Number(amount) * 100);

      if (!Number.isSafeInteger(cents) || cents === 0) {
        throw new Error("Enter a valid non-zero amount.");
      }

      const response = await request(
        "/api/classify",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            description,
            amount_cents: cents,
          }),
        }
      );

      setPrediction(response);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageTitle
        title="ML intelligence"
        description="Transaction classification and human review policy."
      />

      <DataState resource={report}>
        {(data) => (
          <div className="metrics-grid">
            <Metric
              label="Macro-F1"
              value={percent(data.text_model.macro_f1)}
              detail="Merchant-disjoint synthetic test"
              icon={BrainCircuit}
            />
            <Metric
              label="Automated coverage"
              value={percent(
                data.manual_review_policy.coverage
              )}
              detail="Confidence-based acceptance"
            />
            <Metric
              label="Accepted accuracy"
              value={percent(
                data.manual_review_policy.accepted_accuracy
              )}
              detail="Automatically accepted predictions"
              tone="green"
            />
            <Metric
              label="Inference throughput"
              value={`${count(
                Math.round(
                  data.text_model.inference_rows_per_second
                )
              )}/s`}
              detail="Batch benchmark"
            />
          </div>
        )}
      </DataState>

      <Panel
        title="Interactive transaction classifier"
        subtitle="Use simulated descriptions only. Amounts are in USD; expenses are negative."
      >
        <form className="classifier-form"
              onSubmit={classify}>
          <label>
            Transaction description
            <textarea
              value={description}
              maxLength={500}
              minLength={3}
              required
              onChange={(e) =>
                setDescription(e.target.value)
              }
            />
          </label>

          <label>
            Signed amount ($)
            <input
              type="number"
              step="0.01"
              min="-1000000"
              max="1000000"
              value={amount}
              required
              onChange={(e) =>
                setAmount(e.target.value)
              }
            />
          </label>

          <button
            className="button primary"
            disabled={busy}
          >
            <BrainCircuit size={17} />
            {busy ? "Classifying..." : "Classify transaction"}
          </button>
        </form>

        {error && (
          <div className="error-box">{error}</div>
        )}

        {prediction && (
          <div className="prediction-result">
            <div>
              <p>Predicted category</p>
              <h2>{prediction.predicted_category}</h2>
            </div>

            <div>
              <p>Model confidence</p>
              <h2>{percent(prediction.confidence)}</h2>
            </div>

            <Badge value={prediction.review_status} />
          </div>
        )}
      </Panel>

      <Panel title="Classification performance by category">
        <DataState resource={report}>
          {(data) => (
            <DataTable
              rows={data.class_labels.map((category) => ({
                category,
                ...data.per_category_metrics[category],
              }))}
              columns={[
                { key: "category", label: "Category" },
                {
                  key: "precision",
                  label: "Precision",
                  render: percent,
                },
                {
                  key: "recall",
                  label: "Recall",
                  render: percent,
                },
                {
                  key: "f1-score",
                  label: "F1 score",
                  render: percent,
                },
                {
                  key: "support",
                  label: "Test records",
                  render: count,
                },
              ]}
            />
          )}
        </DataState>
      </Panel>
    </>
  );
}


function Platform() {
  const etl = useApi("/api/reports/etl");
  const queries = useApi("/api/reports/queries");
  const postgres = useApi("/api/reports/postgres");
  const health = useApi("/api/health");

  return (
    <>
      <PageTitle
        title="Platform performance"
        description="Measured engineering performance and system availability."
      />

      <DataState resource={etl}>
        {(data) => (
          <div className="metrics-grid">
            <Metric
              label="ETL throughput"
              value={`${count(
                Math.round(data.etl_rows_per_second)
              )}/s`}
              detail="Measured Parquet ETL benchmark"
              icon={Database}
            />
            <Metric
              label="Processed records"
              value={count(data.raw_rows)}
              detail={`${data.total_etl_seconds}s benchmark`}
            />
            <Metric
              label="Defect detection precision"
              value={percent(
                data.defect_detection.precision
              )}
              detail="Controlled synthetic defects"
            />
            <Metric
              label="Defect detection recall"
              value={percent(
                data.defect_detection.recall
              )}
              detail="Controlled synthetic defects"
              tone="green"
            />
          </div>
        )}
      </DataState>

      <Panel title="Analytical query acceleration">
        <DataState resource={queries}>
          {(data) => (
            <DataTable
              rows={data.results}
              columns={[
                { key: "workload", label: "Workload" },
                {
                  key: "pandas_median_ms",
                  label: "Pandas (ms)",
                },
                {
                  key: "duckdb_median_ms",
                  label: "DuckDB (ms)",
                },
                {
                  key: "speedup",
                  label: "Speedup",
                  render: (value) => `${value}×`,
                },
                {
                  key: "latency_reduction_pct",
                  label: "Reduction",
                  render: (value) => `${value}%`,
                },
                {
                  key: "verified",
                  label: "Results",
                  render: (value) =>
                    value ? "Verified" : "Mismatch",
                },
              ]}
            />
          )}
        </DataState>
      </Panel>

      <Panel title="PostgreSQL bulk ingestion">
        <DataState resource={postgres}>
          {(data) => (
            <div className="metrics-grid nested">
              <Metric
                label="Rows loaded"
                value={count(data.rows_loaded)}
              />
              <Metric
                label="Ingestion throughput"
                value={`${count(
                  Math.round(data.rows_per_second)
                )}/s`}
              />
              <Metric
                label="Load duration"
                value={`${data.load_seconds}s`}
              />
              <Metric
                label="Financial balance"
                value={data.balance_verified
                  ? "Verified"
                  : "Mismatch"}
              />
            </div>
          )}
        </DataState>
      </Panel>

      <Panel title="Artifact availability">
        <DataState resource={health}>
          {(data) => (
            <div className="health-grid">
              {Object.entries(data.reports).map(
                ([name, ready]) => (
                  <div key={name}
                       className="health-item">
                    <span>{name}</span>
                    <Badge
                      value={ready
                        ? "available"
                        : "unavailable"}
                    />
                  </div>
                )
              )}
            </div>
          )}
        </DataState>
      </Panel>
    </>
  );
}


function currentPage() {
  const id = window.location.hash.slice(1);

  return NAVIGATION.some((item) => item.id === id)
    ? id
    : "overview";
}


export default function App() {
  const [page, setPage] = useState(currentPage);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const health = useApi("/api/health");

  useEffect(() => {
    const handler = () => {
      setPage(currentPage());
      setSidebarOpen(false);
    };

    window.addEventListener("hashchange", handler);

    return () =>
      window.removeEventListener("hashchange", handler);
  }, []);

  function navigate(id) {
    window.location.hash = id;
    setPage(id);
    setSidebarOpen(false);
  }

  const selected = NAVIGATION.find(
    (item) => item.id === page
  );

  const pages = {
    overview: <Overview />,
    transactions: <Transactions />,
    risk: <ExceptionPage key="risk" type="risk" />,
    reconciliation: (
      <ExceptionPage
        key="reconciliation"
        type="reconciliation"
      />
    ),
    budgets: <ExceptionPage key="budgets" type="budgets" />,
    forecast: <Forecast />,
    models: <Models />,
    platform: <Platform />,
  };

  return (
    <div className="app-shell">

      {sidebarOpen && (
        <button
          className="mobile-overlay"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`sidebar ${
        sidebarOpen ? "open" : ""
      }`}>

        <div className="brand">
          <div className="brand-mark">
            <Activity size={25} />
          </div>

          <div>
            <strong>LedgerLens</strong>
            <span>Financial intelligence</span>
          </div>

          <button
            className="mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <nav>
          {NAVIGATION.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${
                page === item.id ? "active" : ""
              }`}
              onClick={() => navigate(item.id)}
              aria-current={
                page === item.id ? "page" : undefined
              }
            >
              <item.icon size={19} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="workspace-notice">
            <Database size={18} />
            <div>
              <strong>Synthetic workspace</strong>
              <span>Historical financial records</span>
            </div>
          </div>

          <a href="/docs"
             target="_blank"
             rel="noreferrer">
            REST API documentation ↗
          </a>

          <div className="developer">
            <div className="avatar">PP</div>
            <div>
              <strong>Priyanshu Patra</strong>
              <span>Developer · V2.0</span>
            </div>
          </div>
        </div>
      </aside>

      <div className="main-shell">

        <header className="topbar">
          <button
            className="mobile-menu"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open navigation"
          >
            <Menu size={23} />
          </button>

          <div className="breadcrumb">
            Analytics workspace /{" "}
            <strong>{selected.label}</strong>
          </div>

          <button
            className="connection-button"
            onClick={health.refresh}
            title="Refresh backend availability"
          >
            <span className={`status-dot ${
              health.data?.status === "ready"
                ? "online"
                : "offline"
            }`} />

            {health.loading
              ? "Checking API"
              : health.data?.status === "ready"
                ? "API connected"
                : "API unavailable"}
          </button>
        </header>

        <main className="content">

          {pages[page]}

          <footer>
            LedgerLens V2 · Developed by Priyanshu Patra
            <span>
              Synthetic financial analytics ·
              Not connected to live accounts
            </span>
          </footer>

        </main>
      </div>
    </div>
  );
}