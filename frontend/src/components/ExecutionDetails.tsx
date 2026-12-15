import type { QueryResult } from "../types";

interface ExecutionDetailsProps {
  result: QueryResult | null;
}

interface MetricProps {
  label: string;
  value: string;
}

function Metric({ label, value }: MetricProps) {
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <span className="metric-value">{value}</span>
    </div>
  );
}

export default function ExecutionDetails({ result }: ExecutionDetailsProps) {
  if (result === null) {
    return (
      <div className="empty-hint">
        <p className="empty-title">No execution yet</p>
        <p className="muted">Run a query to inspect how it was processed.</p>
      </div>
    );
  }

  const { execution } = result;

  return (
    <div className="execution">
      <div className="metric-grid">
        <Metric label="Statement" value={result.statement_type} />
        <Metric
          label="Duration"
          value={`${execution.duration_ms.toFixed(2)} ms`}
        />
        <Metric label="Rows scanned" value={String(execution.rows_scanned)} />
        <Metric label="Index" value={execution.index_used ?? "Full scan"} />
      </div>

      <div className="plan">
        <p className="plan-title">Plan</p>
        <ol className="plan-steps">
          {execution.plan_steps.map((step, index) => (
            <li key={`${index}-${step}`}>{step}</li>
          ))}
        </ol>
      </div>
    </div>
  );
}
