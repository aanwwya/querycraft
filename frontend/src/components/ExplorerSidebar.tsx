import { useState } from "react";
import type { TableInfo } from "../types";

interface ExplorerSidebarProps {
  tables: TableInfo[];
  loading: boolean;
  error: string | null;
  onSelectTable: (name: string) => void;
}

export default function ExplorerSidebar({
  tables,
  loading,
  error,
  onSelectTable,
}: ExplorerSidebarProps) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  const toggle = (name: string) => {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(name)) {
        next.delete(name);
      } else {
        next.add(name);
      }
      return next;
    });
  };

  return (
    <aside className="explorer">
      <div className="panel-heading">
        <span>Database</span>
        <span className="panel-count">{tables.length}</span>
      </div>

      <div className="explorer-body">
        {loading ? (
          <p className="muted explorer-note">Loading tables...</p>
        ) : null}

        {error ? <p className="error-text">{error}</p> : null}

        {!loading && !error && tables.length === 0 ? (
          <div className="explorer-empty">
            <p>No tables yet.</p>
            <p className="muted">Run a CREATE TABLE query to get started.</p>
          </div>
        ) : null}

        {tables.map((table) => {
          const isOpen = expanded.has(table.name);

          return (
            <div className="table-item" key={table.name}>
              <div className="table-row">
                <button
                  type="button"
                  className="table-toggle"
                  onClick={() => toggle(table.name)}
                  aria-label={`Toggle ${table.name} columns`}
                  aria-expanded={isOpen}
                >
                  {isOpen ? "▾" : "▸"}
                </button>
                <button
                  type="button"
                  className="table-name"
                  onClick={() => onSelectTable(table.name)}
                  title={`Query ${table.name}`}
                >
                  {table.name}
                </button>
                <span className="table-rows">{table.row_count}</span>
              </div>

              {isOpen ? (
                <ul className="column-list">
                  {table.columns.map((column) => (
                    <li className="column-item" key={column.name}>
                      <span className="column-name">{column.name}</span>
                      <span className="column-type">
                        {column.type.toLowerCase()}
                      </span>
                      {column.primary_key ? (
                        <span className="column-pk">PK</span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          );
        })}
      </div>
    </aside>
  );
}
