export type ColumnType = "INTEGER" | "FLOAT" | "TEXT" | "BOOLEAN";

export interface Column {
  name: string;
  type: ColumnType;
  primary_key: boolean;
}

export interface TableSummary {
  name: string;
  row_count: number;
  column_count: number;
}

export interface TableSchema {
  name: string;
  columns: Column[];
  row_count: number;
}

export interface TableInfo extends TableSummary {
  columns: Column[];
}

export interface ExecutionDetails {
  duration_ms: number;
  plan_steps: string[];
  rows_scanned: number;
  index_used: string | null;
}

export interface QueryResult {
  ok: true;
  statement_type: string;
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  message: string;
  execution: ExecutionDetails;
}

export interface QueryErrorInfo {
  code: string;
  message: string;
}

export type QueryState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; result: QueryResult }
  | { status: "empty"; result: QueryResult }
  | { status: "error"; error: QueryErrorInfo };
