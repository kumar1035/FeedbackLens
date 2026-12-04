// Icon + word + color, so sentiment is never shown by color alone.
const ICONS = { positive: "▲", negative: "▼", neutral: "●" };

export default function SentimentBadge({ sentiment }) {
  return (
    <span className={`badge badge-${sentiment}`}>
      {ICONS[sentiment]} {sentiment}
    </span>
  );
}
