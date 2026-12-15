import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ExplorerSidebar from "./ExplorerSidebar";
import type { TableInfo } from "../types";

const tables: TableInfo[] = [
  {
    name: "students",
    row_count: 3,
    column_count: 2,
    columns: [
      { name: "id", type: "INTEGER", primary_key: true },
      { name: "name", type: "TEXT", primary_key: false },
    ],
  },
];

describe("ExplorerSidebar", () => {
  it("lists tables with their row counts", () => {
    render(
      <ExplorerSidebar
        tables={tables}
        loading={false}
        error={null}
        onSelectTable={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "students" }),
    ).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.queryByText("id")).not.toBeInTheDocument();
  });

  it("expands columns and marks the primary key", async () => {
    const user = userEvent.setup();

    render(
      <ExplorerSidebar
        tables={tables}
        loading={false}
        error={null}
        onSelectTable={vi.fn()}
      />,
    );

    await user.click(
      screen.getByRole("button", { name: /toggle students columns/i }),
    );

    expect(screen.getByText("id")).toBeInTheDocument();
    expect(screen.getByText("name")).toBeInTheDocument();
    expect(screen.getByText("PK")).toBeInTheDocument();
    expect(screen.getByText("integer")).toBeInTheDocument();
    expect(screen.getByText("text")).toBeInTheDocument();
  });

  it("asks for a query when a table is selected", async () => {
    const user = userEvent.setup();
    const onSelectTable = vi.fn();

    render(
      <ExplorerSidebar
        tables={tables}
        loading={false}
        error={null}
        onSelectTable={onSelectTable}
      />,
    );

    await user.click(screen.getByRole("button", { name: "students" }));
    expect(onSelectTable).toHaveBeenCalledWith("students");
  });

  it("shows loading, empty and error states", () => {
    const { rerender } = render(
      <ExplorerSidebar
        tables={[]}
        loading={true}
        error={null}
        onSelectTable={vi.fn()}
      />,
    );
    expect(screen.getByText("Loading tables...")).toBeInTheDocument();

    rerender(
      <ExplorerSidebar
        tables={[]}
        loading={false}
        error={null}
        onSelectTable={vi.fn()}
      />,
    );
    expect(screen.getByText("No tables yet.")).toBeInTheDocument();

    rerender(
      <ExplorerSidebar
        tables={[]}
        loading={false}
        error="offline"
        onSelectTable={vi.fn()}
      />,
    );
    expect(screen.getByText("offline")).toBeInTheDocument();
  });
});
