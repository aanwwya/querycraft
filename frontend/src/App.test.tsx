import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { ApiError, api } from "./api/client";
import type { QueryResult, TableSchema } from "./types";

vi.mock("./api/client", () => {
  class MockApiError extends Error {
    readonly code: string;

    constructor(message: string, code = "REQUEST_FAILED") {
      super(message);
      this.name = "ApiError";
      this.code = code;
    }
  }

  return {
    ApiError: MockApiError,
    api: {
      health: vi.fn(),
      listTables: vi.fn(),
      getSchema: vi.fn(),
      runQuery: vi.fn(),
    },
  };
});

vi.mock("./components/SqlEditor", () => ({
  default: (props: {
    value: string;
    onChange: (value: string) => void;
    onRun: () => void;
    running: boolean;
  }) => (
    <div>
      <textarea
        aria-label="sql"
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
      />
      <button type="button" onClick={props.onRun} disabled={props.running}>
        Run stub
      </button>
    </div>
  ),
}));

const mockedApi = vi.mocked(api);

const schema: TableSchema = {
  name: "students",
  row_count: 2,
  columns: [
    { name: "id", type: "INTEGER", primary_key: true },
    { name: "name", type: "TEXT", primary_key: false },
  ],
};

function result(overrides: Partial<QueryResult> = {}): QueryResult {
  return {
    ok: true,
    statement_type: "SELECT",
    columns: ["id", "name"],
    rows: [
      { id: 1, name: "Ada" },
      { id: 2, name: "Grace" },
    ],
    row_count: 2,
    message: "2 row(s) returned",
    execution: {
      duration_ms: 0.4,
      plan_steps: ["validate statement", "load table 'students'"],
      rows_scanned: 2,
      index_used: null,
    },
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  mockedApi.health.mockResolvedValue({ status: "ok", tables: 1 });
  mockedApi.listTables.mockResolvedValue([
    { name: "students", row_count: 2, column_count: 2 },
  ]);
  mockedApi.getSchema.mockResolvedValue(schema);
});

describe("App", () => {
  it("loads tables and reports a connected engine", async () => {
    render(<App />);

    expect(
      await screen.findByRole("button", { name: "students" }),
    ).toBeInTheDocument();
    expect(screen.getByText("engine connected")).toBeInTheDocument();
    expect(mockedApi.getSchema).toHaveBeenCalledWith("students");
  });

  it("runs a select and renders the returned rows", async () => {
    const user = userEvent.setup();
    mockedApi.runQuery.mockResolvedValue(result());

    render(<App />);

    const editor = await screen.findByLabelText("sql");
    await user.clear(editor);
    await user.type(editor, "SELECT * FROM students;");
    await user.click(screen.getByRole("button", { name: "Run stub" }));

    await waitFor(() =>
      expect(mockedApi.runQuery).toHaveBeenCalledWith(
        "SELECT * FROM students;",
      ),
    );
    expect(
      await screen.findByRole("cell", { name: "Ada" }),
    ).toBeInTheDocument();
    expect(mockedApi.listTables).toHaveBeenCalledTimes(1);
  });

  it("refreshes the explorer after a write statement", async () => {
    const user = userEvent.setup();
    mockedApi.runQuery.mockResolvedValue(
      result({
        statement_type: "CREATE",
        columns: [],
        rows: [],
        row_count: 0,
        message: "table 'students' created",
      }),
    );

    render(<App />);
    await screen.findByRole("button", { name: "students" });

    const editor = screen.getByLabelText("sql");
    await user.clear(editor);
    await user.type(editor, "CREATE TABLE students (id INTEGER PRIMARY KEY);");
    await user.click(screen.getByRole("button", { name: "Run stub" }));

    await waitFor(() => expect(mockedApi.listTables).toHaveBeenCalledTimes(2));
  });

  it("shows engine errors returned by the api", async () => {
    const user = userEvent.setup();
    mockedApi.runQuery.mockRejectedValue(
      new ApiError("table 'missing' does not exist", "TABLE_NOT_FOUND"),
    );

    render(<App />);
    const editor = await screen.findByLabelText("sql");
    await user.clear(editor);
    await user.type(editor, "SELECT * FROM missing;");
    await user.click(screen.getByRole("button", { name: "Run stub" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("TABLE_NOT_FOUND");
    expect(alert).toHaveTextContent("table 'missing' does not exist");
  });

  it("runs the current query on ctrl+enter", async () => {
    mockedApi.runQuery.mockResolvedValue(result());

    render(<App />);
    await screen.findByLabelText("sql");

    fireEvent.keyDown(window, { key: "Enter", ctrlKey: true });

    await waitFor(() => expect(mockedApi.runQuery).toHaveBeenCalledTimes(1));
  });

  it("reports an offline engine when the api is unreachable", async () => {
    mockedApi.health.mockRejectedValue(new Error("connection refused"));

    render(<App />);

    expect(await screen.findByText("engine offline")).toBeInTheDocument();
    expect(
      await screen.findByText("Unable to reach the engine."),
    ).toBeInTheDocument();
  });
});
