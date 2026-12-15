import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import ResultsPanel from "./ResultsPanel";
import type { QueryResult } from "../types";

function selectResult(overrides: Partial<QueryResult> = {}): QueryResult {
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
      duration_ms: 1.23,
      plan_steps: ["validate statement", "load table 'students'", "full scan"],
      rows_scanned: 2,
      index_used: null,
    },
    ...overrides,
  };
}

describe("ResultsPanel", () => {
  it("prompts for a query while idle", () => {
    render(<ResultsPanel state={{ status: "idle" }} />);
    expect(screen.getByText("Ready when you are")).toBeInTheDocument();
  });

  it("renders a select result as a table", () => {
    render(
      <ResultsPanel state={{ status: "success", result: selectResult() }} />,
    );

    expect(
      screen.getByRole("columnheader", { name: "id" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("columnheader", { name: "name" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Ada" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Grace" })).toBeInTheDocument();
    expect(screen.getByText("2 row(s) returned")).toBeInTheDocument();
  });

  it("renders an empty result as a hint", () => {
    render(
      <ResultsPanel
        state={{
          status: "empty",
          result: selectResult({ rows: [], row_count: 0 }),
        }}
      />,
    );

    expect(screen.getByText("No rows returned")).toBeInTheDocument();
  });

  it("renders engine errors with their code", () => {
    render(
      <ResultsPanel
        state={{
          status: "error",
          error: {
            code: "TABLE_NOT_FOUND",
            message: "table 'x' does not exist",
          },
        }}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("TABLE_NOT_FOUND");
    expect(screen.getByRole("alert")).toHaveTextContent(
      "table 'x' does not exist",
    );
  });

  it("summarises write statements", () => {
    const { container } = render(
      <ResultsPanel
        state={{
          status: "success",
          result: selectResult({
            statement_type: "INSERT",
            columns: [],
            rows: [],
            row_count: 2,
            message: "2 row(s) inserted",
          }),
        }}
      />,
    );

    expect(container.querySelector(".write-title")).toHaveTextContent(
      "2 row(s) inserted",
    );
    expect(screen.getByText("Statement type: INSERT")).toBeInTheDocument();
  });

  it("shows execution metrics and plan steps", async () => {
    const user = userEvent.setup();

    render(
      <ResultsPanel
        state={{
          status: "success",
          result: selectResult({
            execution: {
              duration_ms: 0.5,
              plan_steps: ["validate statement", "primary key lookup on 'id'"],
              rows_scanned: 1,
              index_used: "PRIMARY KEY (id)",
            },
          }),
        }}
      />,
    );

    await user.click(screen.getByRole("tab", { name: "Execution" }));

    expect(screen.getByText("0.50 ms")).toBeInTheDocument();
    expect(screen.getByText("PRIMARY KEY (id)")).toBeInTheDocument();
    expect(screen.getByText("primary key lookup on 'id'")).toBeInTheDocument();
  });
});
