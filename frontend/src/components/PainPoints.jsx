// Additional feature: the sub-themes with the most negative mentions (counted in PostgreSQL).
export default function PainPoints({ painPoints, onSelect }) {
  const max = Math.max(1, ...painPoints.map((p) => p.negative_count));
  return (
    <section className="card">
      <h2>Top Customer Pain Points</h2>
      <p className="hint">Sub-themes with the most negative mentions. Click one to read the complaints.</p>
      {painPoints.length === 0 ? (
        <p className="empty-text">No negative feedback found for these filters.</p>
      ) : (
        <ol className="pain-list">
          {painPoints.map((p, i) => (
            <li key={`${p.theme}-${p.sub_theme}`} onClick={() => onSelect(p.theme, p.sub_theme)} title="Show reviews">
              <span className="pain-rank">{i + 1}</span>
              <div className="pain-body">
                <div className="pain-title">
                  <strong>{p.sub_theme}</strong> <span className="muted">· {p.theme}</span>
                </div>
                <div className="pain-bar">
                  <div style={{ width: `${(100 * p.negative_count) / max}%` }} />
                </div>
              </div>
              <div className="pain-count">
                <strong>{p.negative_count}</strong> negative
                <div className="muted small">{p.negative_percent}% of {p.total_mentions} mentions</div>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
