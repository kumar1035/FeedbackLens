const STATUS_LABELS = { pending: "Pending", running: "Processing", completed: "Completed", failed: "Failed" };

export default function Header({ job }) {
  return (
    <header className="header">
      <div>
        <span className="logo">Zesto</span>
        <span className="title">Review Insights</span>
      </div>
      <div className="header-status">
        Last analysis:{" "}
        {job ? (
          <span className={`pill pill-${job.status}`}>{STATUS_LABELS[job.status]}</span>
        ) : (
          <span className="muted">none yet</span>
        )}
      </div>
    </header>
  );
}
