import { useEffect, useState } from "react";
import { getJSON, themeReviewsPath } from "../api.js";
import SentimentBadge from "./SentimentBadge.jsx";

// Selected theme: its sub-themes and the original reviews behind the numbers.
export default function ThemeDrilldown({ theme, themeName, initialSubTheme, filters, onClose }) {
  const [subTheme, setSubTheme] = useState(initialSubTheme || "");
  const [sentiment, setSentiment] = useState(initialSubTheme ? "negative" : "");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setData(null);
    getJSON(themeReviewsPath(themeName), { ...filters, sub_theme: subTheme, sentiment })
      .then((d) => { setData(d); setError(""); })
      .catch((e) => setError(e.message));
  }, [themeName, subTheme, sentiment, filters]);

  return (
    <section className="card drilldown">
      <div className="drill-head">
        <div>
          <h2>{themeName}</h2>
          {theme && (
            <p className="hint">
              {theme.review_count} reviews · {theme.positive} positive · {theme.negative} negative · {theme.neutral} neutral
            </p>
          )}
        </div>
        <button className="link" onClick={onClose}>Close ✕</button>
      </div>

      {theme && (
        <div className="subthemes">
          <div className="filters-label">Sub-themes</div>
          <div className="chips">
            <button className={`chip ${subTheme === "" ? "chip-active" : ""}`} onClick={() => setSubTheme("")}>
              All ({theme.review_count})
            </button>
            {theme.sub_themes.map((s) => (
              <button key={s.sub_theme} className={`chip ${subTheme === s.sub_theme ? "chip-active" : ""}`}
                      onClick={() => setSubTheme(s.sub_theme)} title={`${s.positive} positive · ${s.negative} negative · ${s.neutral} neutral`}>
                {s.sub_theme} ({s.review_count})
                <MiniBar row={s} />
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="chips">
        <span className="filters-label">Sentiment:</span>
        {["", "positive", "negative", "neutral"].map((s) => (
          <button key={s || "all"} className={`chip ${sentiment === s ? "chip-active" : ""}`} onClick={() => setSentiment(s)}>
            {s || "All"}
          </button>
        ))}
      </div>

      {error && <div className="banner banner-error">{error}</div>}
      {!data && !error && <p className="empty-text">Loading reviews…</p>}
      {data && data.count === 0 && <p className="empty-text">No reviews match these filters.</p>}
      {data && data.count > 0 && (
        <>
          <p className="hint">{data.count} reviews{data.count > data.reviews.length ? ` (showing ${data.reviews.length})` : ""}</p>
          <ul className="reviews">
            {data.reviews.map((r) => <ReviewCard key={r.review_id} review={r} themeName={themeName} />)}
          </ul>
        </>
      )}
    </section>
  );
}

function ReviewCard({ review, themeName }) {
  return (
    <li className="review">
      <p className="review-text">“{review.review_text}”</p>
      <div className="review-meta">
        <span className="stars" title={`${review.rating} out of 5`}>
          {"★".repeat(review.rating)}<span className="stars-off">{"★".repeat(5 - review.rating)}</span>
        </span>
        <span>{review.date}</span>
        <span>{review.city}</span>
        <span>{review.platform}</span>
        <span className="muted">{review.review_id}</span>
      </div>
      <div className="review-labels">
        {review.assignments.map((a) => (
          <span key={a.theme} className={`label ${a.theme === themeName ? "label-current" : ""}`}>
            {a.theme} › {a.sub_theme} <SentimentBadge sentiment={a.sentiment} />
          </span>
        ))}
      </div>
    </li>
  );
}

function MiniBar({ row }) {
  const total = row.positive + row.negative + row.neutral || 1;
  return (
    <span className="minibar" aria-hidden="true">
      {["positive", "negative", "neutral"].map((k) => (
        <span key={k} className={`seg-${k}`} style={{ width: `${(100 * row[k]) / total}%` }} />
      ))}
    </span>
  );
}
