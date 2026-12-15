import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api/client";
import ExplorerSidebar from "./components/ExplorerSidebar";
import ResultsPanel from "./components/ResultsPanel";
import StatusBar from "./components/StatusBar";
import TopBar from "./components/TopBar";
import type { QueryState, TableInfo } from "./types";

const SqlEditor = lazy(() => import("./components/SqlEditor"));

const DEFAULT_SQL = `CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  name TEXT,
  gpa FLOAT,
  active BOOLEAN
);`;

export default function App() {
  const [sql, setSql] = useState(DEFAULT_SQL);
  const [queryState, setQueryState] = useState<QueryState>({ status: "idle" });
  const [tables, setTables] = useState<TableInfo[]>([]);
  const [tablesLoading, setTablesLoading] = useState(true);
  const [tablesError, setTablesError] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);
  const [refreshing, setRefreshing] = useState(true);

  const loadDatabase = useCallback(async () => {
    try {
      await api.health();
      setConnected(true);

      const summaries = await api.listTables();
      const schemas = await Promise.all(
        summaries.map((table) => api.getSchema(table.name)),
      );

      setTables(
        summaries.map((table, index) => ({
          ...table,
          columns: schemas[index].columns,
        })),
      );
      setTablesError(null);
    } catch (error) {
      setConnected(false);
      setTablesError(
        error instanceof ApiError
          ? error.message
          : "Unable to reach the engine.",
      );
    } finally {
      setTablesLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadDatabase();
  }, [loadDatabase]);

  const refresh = useCallback(() => {
    setRefreshing(true);
    void loadDatabase();
  }, [loadDatabase]);

  const runQuery = useCallback(async () => {
    const statement = sql.trim();
    if (statement.length === 0) {
      return;
    }

    setQueryState({ status: "loading" });

    try {
      const result = await api.runQuery(statement);
      const isEmpty =
        result.statement_type === "SELECT" && result.rows.length === 0;

      setQueryState({
        status: isEmpty ? "empty" : "success",
        result,
      });

      if (result.statement_type !== "SELECT") {
        void loadDatabase();
      } else {
        setConnected(true);
      }
    } catch (error) {
      if (error instanceof ApiError) {
        setQueryState({
          status: "error",
          error: { code: error.code, message: error.message },
        });
      } else {
        setConnected(false);
        setQueryState({
          status: "error",
          error: {
            code: "NETWORK_ERROR",
            message: "Unable to reach the engine.",
          },
        });
      }
    }
  }, [sql, loadDatabase]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
        event.preventDefault();
        void runQuery();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [runQuery]);

  const selectTable = useCallback((name: string) => {
    setSql(`SELECT * FROM ${name} LIMIT 50;`);
  }, []);

  return (
    <div className="app">
      <TopBar
        connected={connected}
        tableCount={tables.length}
        refreshing={refreshing}
        onRefresh={refresh}
      />
      <div className="workspace-layout">
        <ExplorerSidebar
          tables={tables}
          loading={tablesLoading}
          error={tablesError}
          onSelectTable={selectTable}
        />
        <main className="workspace">
          <Suspense
            fallback={
              <section className="editor-pane">
                <div className="panel-heading">
                  <span>SQL editor</span>
                </div>
                <p className="editor-loading">Loading editor...</p>
              </section>
            }
          >
            <SqlEditor
              value={sql}
              onChange={setSql}
              onRun={() => void runQuery()}
              running={queryState.status === "loading"}
            />
          </Suspense>
          <ResultsPanel state={queryState} />
        </main>
      </div>
      <StatusBar
        state={queryState}
        tableCount={tables.length}
        connected={connected}
      />
    </div>
  );
}
