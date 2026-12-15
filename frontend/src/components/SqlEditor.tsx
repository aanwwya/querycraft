import "../monaco";
import Editor from "@monaco-editor/react";

interface SqlEditorProps {
  value: string;
  onChange: (value: string) => void;
  onRun: () => void;
  running: boolean;
}

export default function SqlEditor({
  value,
  onChange,
  onRun,
  running,
}: SqlEditorProps) {
  return (
    <section className="editor-pane">
      <div className="panel-heading">
        <span>SQL editor</span>
        <button
          type="button"
          className="run-button"
          onClick={onRun}
          disabled={running || value.trim().length === 0}
        >
          {running ? "Running..." : "Run query"}
          <span className="shortcut">Ctrl+Enter</span>
        </button>
      </div>

      <div className="editor-host">
        <Editor
          height="100%"
          defaultLanguage="sql"
          value={value}
          onChange={(next) => onChange(next ?? "")}
          theme="vs"
          options={{
            minimap: { enabled: false },
            fontSize: 13,
            fontFamily: "'JetBrains Mono', Consolas, monospace",
            lineNumbers: "on",
            scrollBeyondLastLine: false,
            padding: { top: 12, bottom: 12 },
            renderLineHighlight: "none",
            tabSize: 2,
            wordWrap: "on",
            overviewRulerLanes: 0,
            scrollbar: {
              verticalScrollbarSize: 8,
              horizontalScrollbarSize: 8,
            },
          }}
        />
      </div>
    </section>
  );
}
