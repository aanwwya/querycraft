import type { QueryResult, TableSchema, TableSummary } from "../types";

export class ApiError extends Error {
  readonly code: string;

  constructor(message: string, code = "REQUEST_FAILED") {
    super(message);
    this.name = "ApiError";
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);

  if (!response.ok) {
    let message = `request failed with status ${response.status}`;
    let code = "REQUEST_FAILED";

    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
        detail?: string;
      };
      if (body.error?.message) {
        message = body.error.message;
        code = body.error.code ?? code;
      } else if (typeof body.detail === "string") {
        message = body.detail;
      }
    } catch {
      // keep the fallback message when the body is not json
    }

    throw new ApiError(message, code);
  }

  return (await response.json()) as T;
}

export const api = {
  health: () => request<{ status: string; tables: number }>("/api/health"),

  listTables: () => request<TableSummary[]>("/api/tables"),

  getSchema: (name: string) =>
    request<TableSchema>(`/api/tables/${encodeURIComponent(name)}`),

  runQuery: (sql: string) =>
    request<QueryResult>("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql }),
    }),
};
