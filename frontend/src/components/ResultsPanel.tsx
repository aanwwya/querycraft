import { useState } from "react";
import type { QueryResult, QueryState } from "../types";
import ErrorBanner from "./ErrorBanner";
import ExecutionDetails from "./ExecutionDetails";

interface ResultsPanelProps {
  state: QueryState;
}

type Tab = "results" | "execution";

function formatCell(value: unknown): string {
  if (value === null || value === undefined) {
    return "null";
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  return String(value);
}

function EmptyHint({ title, body }: { title: string; body: string }) {
  return (
    <div className="empty-hint">
      <p className="empty-title">{title}</p>
      <p className="muted">{body}</p>
    </div>
  );
}

function LoadingRows() {
  return (
    <div className="skeleton" aria-label="Loading results">
      <div className="skeleton-row" style={{ width: "38%" }} />
      <div className="skeleton-row" style={{ width: "72%" }} />
      <div className="skeleton-row" style={{ width: "55%" }} />
      <div className="skeleton-row" style={{ width: "64%" }} />
    </div>
  );
}

function DataTable({ result }: { result: QueryResult }) {
  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            {result.columns.map((column) => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row, index) => (
            <tr key={index}>
              {result.columns.map((column) => (
                <td key={column}>{formatCell(row[column])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function WriteSummary({ result }: { result: QueryResult }) {
  return (
    <div className="write-summary">
      <span className="write-count">{result.row_count}</span>
      <div>
        <p className="write-title">{result.message}</p>
        <p className="muted">Statement type: {result.statement_type}</p>
      </div>
    </div>
  );
}

function ResultsView({ state }: { state: QueryState }) {
  if (state.status === "idle") {
    return (
      <EmptyHint
        title="Ready when you are"
        body="Run a query to see rows and execution details."
      />
    );
  }

  if (state.status === "loading") {
    return <LoadingRows />;
  }

  if (state.status === "error") {
    return (
      <ErrorBanner code={state.error.code} message={state.error.message} />
    );
  }

  if (state.status === "empty") {
    return (
      <EmptyHint
        title="No rows returned"
        body="The query ran successfully but matched no rows."
      />
    );
  }

  if (state.result.statement_type !== "SELECT") {
    return <WriteSummary result={state.result} />;
  }

  return <DataTable result={state.result} />;
}

export default function ResultsPanel({ state }: ResultsPanelProps) {
  const [tab, setTab] = useState<Tab>("results");
  const result =
    state.status === "success" || state.status === "empty"
      ? state.result
      : null;

  return (
    <section className="results-pane">
      <div className="panel-heading results-heading">
        <div className="tabs" role="tablist" aria-label="Result views">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "results"}
            className={`tab ${tab === "results" ? "is-active" : ""}`}
            onClick={() => setTab("results")}
          >
            Results
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "execution"}
            className={`tab ${tab === "execution" ? "is-active" : ""}`}
            onClick={() => setTab("execution")}
          >
            Execution
          </button>
        </div>
        {result ? <span className="result-meta">{result.message}</span> : null}
      </div>

      <div className="results-body">
        {tab === "execution" ? (
          <ExecutionDetails result={result} />
        ) : (
          <ResultsView state={state} />
        )}
      </div>
    </section>
  );
}
