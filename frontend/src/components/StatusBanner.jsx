// Shows the analysis progress and any problem (missing key, failures) in plain words.
export default function StatusBanner({ overview }) {
  const job = overview.latest_job;
  const messages = [];

  if (!overview.llm_configured) {
    messages.push(
      <div key="key" className="banner banner-warning">
        <strong>AI analysis is switched off:</strong> no GEMINI_API_KEY is configured. You can still upload
        reviews, but themes and sentiment will only appear after the key is added to <code>.env</code> and the
        containers are recreated (<code>docker compose up -d</code>).
      </div>
    );
  }
  if (job && (job.status === "pending" || job.status === "running")) {
    messages.push(
      <div key="progress" className="banner banner-info">
        <div className="progress-row">
          <strong>{job.status === "pending" ? "Waiting to start analysis…" : "Analysing reviews with AI…"}</strong>
          <span>
            {job.processed_reviews} of {job.total_reviews} reviews ({job.progress_percent}%)
          </span>
        </div>
        <div className="progress">
          <div className="progress-fill" style={{ width: `${job.progress_percent}%` }} />
        </div>
        {job.error_message && overview.llm_configured && (
          <div className="small">Last issue (will retry): {job.error_message}</div>
        )}
      </div>
    );
  }
  if (job && job.status === "failed") {
    messages.push(
      <div key="failed" className="banner banner-error">
        <strong>Analysis failed or is incomplete:</strong> {job.error_message || "unknown error"} (
        {job.processed_reviews} of {job.total_reviews} reviews processed). Restarting the worker retries
        unfinished reviews.
      </div>
    );
  }
  return messages;
}
