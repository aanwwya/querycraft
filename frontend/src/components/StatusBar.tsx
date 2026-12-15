import type { QueryState } from "../types";

interface StatusBarProps {
  state: QueryState;
  tableCount: number;
  connected: boolean;
}

function describe(state: QueryState): string {
  if (state.status === "loading") {
    return "running query";
  }

  if (state.status === "success" || state.status === "empty") {
    const { result } = state;
    return [
      result.statement_type,
      `${result.row_count} rows`,
      `${result.execution.duration_ms.toFixed(2)} ms`,
      result.execution.index_used ?? "full scan",
    ].join(" · ");
  }

  if (state.status === "error") {
    return `error · ${state.error.code}`;
  }

  return "idle";
}

export default function StatusBar({
  state,
  tableCount,
  connected,
}: StatusBarProps) {
  return (
    <footer className="statusbar">
      <span>{describe(state)}</span>
      <span className="statusbar-right">
        {connected ? "local engine" : "offline"} · {tableCount}{" "}
        {tableCount === 1 ? "table" : "tables"}
      </span>
    </footer>
  );
}
