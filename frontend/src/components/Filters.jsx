// Filters are sent as query parameters (?city=&platform=&rating=); the backend filters in PostgreSQL.
export default function Filters({ options, filters, onChange, onClear }) {
  const set = (key) => (e) => onChange({ ...filters, [key]: e.target.value });
  const active = Object.values(filters).some(Boolean);

  return (
    <div className="filters">
      <span className="filters-label">Filter reviews:</span>
      <Select label="City" value={filters.city} onChange={set("city")} values={options.cities} />
      <Select label="Platform" value={filters.platform} onChange={set("platform")} values={options.platforms} />
      <Select label="Rating" value={filters.rating} onChange={set("rating")} values={options.ratings}
              format={(r) => `${r} ★`} />
      {active && <button className="link" onClick={onClear}>Clear filters</button>}
    </div>
  );
}

function Select({ label, value, onChange, values, format = (v) => v }) {
  return (
    <label className="select">
      {label}
      <select value={value} onChange={onChange}>
        <option value="">All</option>
        {values.map((v) => (
          <option key={v} value={v}>{format(v)}</option>
        ))}
      </select>
    </label>
  );
}
