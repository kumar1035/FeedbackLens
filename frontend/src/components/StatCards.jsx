export default function StatCards({ overview }) {
  const mentions = overview.positive + overview.negative + overview.neutral;
  const pct = (n) => (mentions ? `${Math.round((100 * n) / mentions)}% of theme mentions` : "no mentions yet");
  const cards = [
    { label: "Total Reviews", value: overview.total_reviews,
      sub: `${overview.analysed_reviews} analysed · ${overview.no_topic_reviews} with no real content` },
    { label: "Themes Discovered", value: overview.themes_discovered, sub: "found by AI from the reviews" },
    { label: "Positive", value: overview.positive, sub: pct(overview.positive), tone: "positive" },
    { label: "Negative", value: overview.negative, sub: pct(overview.negative), tone: "negative" },
    { label: "Neutral", value: overview.neutral, sub: pct(overview.neutral), tone: "neutral" },
  ];
  return (
    <div className="stats">
      {cards.map((c) => (
        <div key={c.label} className="card stat">
          <div className="stat-label">
            {c.tone && <span className={`dot dot-${c.tone}`} />}
            {c.label}
          </div>
          <div className="stat-value">{c.value}</div>
          <div className="stat-sub">{c.sub}</div>
        </div>
      ))}
    </div>
  );
}
