import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

// Colors come from CSS variables (see styles.css) so light and dark mode both work.
export const SENTIMENT_COLORS = {
  positive: "var(--positive)",
  negative: "var(--negative)",
  neutral: "var(--neutral)",
};

// Horizontal stacked bar per theme: positive / negative / neutral mentions. Click a bar to drill down.
export default function ThemeChart({ themes, selected, onSelect }) {
  const height = 60 + themes.length * 40;
  const handleClick = (bar) => {
    const theme = bar?.payload?.theme ?? bar?.theme; // Recharts passes the clicked row's data
    if (theme) onSelect(theme);
  };

  const Tick = ({ x, y, payload }) => (
    <text x={x - 6} y={y} dy={4} textAnchor="end" className={payload.value === selected ? "tick tick-selected" : "tick"}
          style={{ cursor: "pointer" }} onClick={() => onSelect(payload.value)}>
      {payload.value}
    </text>
  );

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={themes} layout="vertical" margin={{ top: 4, right: 48, left: 8, bottom: 4 }} barCategoryGap={10}>
        <CartesianGrid horizontal={false} stroke="var(--grid)" />
        <XAxis type="number" allowDecimals={false} stroke="var(--axis)" tick={{ fill: "var(--muted)", fontSize: 12 }} />
        <YAxis type="category" dataKey="theme" width={150} tick={<Tick />} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ fill: "var(--hover)" }} content={<ThemeTooltip />} />
        <Legend wrapperStyle={{ fontSize: 13 }} />
        {["positive", "negative", "neutral"].map((key, i, all) => (
          <Bar key={key} dataKey={key} stackId="s" name={key[0].toUpperCase() + key.slice(1)}
               fill={SENTIMENT_COLORS[key]} stroke="var(--surface)" strokeWidth={2}
               radius={i === all.length - 1 ? [0, 4, 4, 0] : 0}
               onClick={handleClick} style={{ cursor: "pointer" }}>
            {i === all.length - 1 && (
              <LabelList dataKey="review_count" position="right" className="bar-total" />
            )}
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

function ThemeTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const t = payload[0].payload;
  return (
    <div className="tooltip">
      <strong>{t.theme}</strong> · {t.review_count} reviews
      <div><span className="dot dot-positive" /> Positive {t.positive}</div>
      <div><span className="dot dot-negative" /> Negative {t.negative}</div>
      <div><span className="dot dot-neutral" /> Neutral {t.neutral}</div>
      <div className="muted small">Click to see the reviews</div>
    </div>
  );
}
