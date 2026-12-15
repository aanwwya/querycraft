interface TopBarProps {
  connected: boolean;
  tableCount: number;
  refreshing: boolean;
  onRefresh: () => void;
}

export default function TopBar({
  connected,
  tableCount,
  refreshing,
  onRefresh,
}: TopBarProps) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="brand-mark">Q</span>
        <span className="brand-name">QueryCraft</span>
      </div>

      <div className="topbar-meta">
        <span
          className={`connection ${connected ? "is-online" : "is-offline"}`}
        >
          <span className="connection-dot" />
          {connected ? "engine connected" : "engine offline"}
        </span>
        <span className="topbar-divider" />
        <span className="topbar-stat">
          {tableCount} {tableCount === 1 ? "table" : "tables"}
        </span>
        <button
          type="button"
          className="ghost-button"
          onClick={onRefresh}
          disabled={refreshing}
        >
          {refreshing ? "Refreshing" : "Refresh"}
        </button>
      </div>
    </header>
  );
}
