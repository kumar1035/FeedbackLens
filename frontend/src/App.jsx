import { useCallback, useEffect, useState } from "react";
import { getJSON } from "./api.js";
import Header from "./components/Header.jsx";
import UploadCard from "./components/UploadCard.jsx";
import StatusBanner from "./components/StatusBanner.jsx";
import Filters from "./components/Filters.jsx";
import StatCards from "./components/StatCards.jsx";
import ThemeChart from "./components/ThemeChart.jsx";
import PainPoints from "./components/PainPoints.jsx";
import ThemeDrilldown from "./components/ThemeDrilldown.jsx";

const EMPTY_FILTERS = { city: "", platform: "", rating: "" };
const POLL_MS = 3000;

export default function App() {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [overview, setOverview] = useState(null);
  const [themes, setThemes] = useState([]);
  const [painPoints, setPainPoints] = useState([]);
  // Which theme is open in the drill-down; subTheme is set when coming from a pain point.
  const [selection, setSelection] = useState(null); // { theme, subTheme }
  const selectTheme = (theme, subTheme = "") => {
    setSelection({ theme, subTheme });
    setTimeout(() => document.getElementById("drilldown")?.scrollIntoView({ behavior: "smooth" }), 50);
  };
  const [error, setError] = useState("");

  // Load every dashboard number from the API (all computed in PostgreSQL).
  const loadDashboard = useCallback(async () => {
    try {
      const [ov, th, pp] = await Promise.all([
        getJSON("analytics/overview", filters),
        getJSON("analytics/themes", filters),
        getJSON("analytics/pain-points", filters),
      ]);
      setOverview(ov);
      setThemes(th.themes);
      setPainPoints(pp.pain_points);
      setError("");
    } catch (e) {
      setError("Could not reach the API. Is the backend running? " + e.message);
    }
  }, [filters]);

  useEffect(() => { loadDashboard(); }, [loadDashboard]);

  // While the worker is classifying, refresh every few seconds so progress and charts update.
  const jobStatus = overview?.latest_job?.status;
  const processing = jobStatus === "pending" || jobStatus === "running";
  useEffect(() => {
    if (!processing) return;
    const timer = setInterval(loadDashboard, POLL_MS);
    return () => clearInterval(timer);
  }, [processing, loadDashboard]);

  const hasReviews = overview && overview.total_reviews > 0;

  return (
    <div className="page">
      <Header job={overview?.latest_job} />

      {error && <div className="banner banner-error">{error}</div>}
      {overview && <StatusBanner overview={overview} />}

      {overview && !hasReviews && !filtersActive(filters) && (
        <div className="card empty">
          <h2>No reviews yet</h2>
          <p>Upload a CSV of customer reviews to discover what customers are talking about.</p>
        </div>
      )}

      <UploadCard onUploaded={loadDashboard} />

      {overview && (overview.filter_options.cities.length > 0) && (
        <>
          <Filters options={overview.filter_options} filters={filters} onChange={setFilters}
                   onClear={() => setFilters(EMPTY_FILTERS)} />
          <StatCards overview={overview} />

          <div className="grid-2">
            <section className="card">
              <h2>Themes</h2>
              <p className="hint">Number of mentions per theme, split by sentiment. Click a theme to see its reviews.</p>
              {themes.length === 0 ? (
                <p className="empty-text">
                  {processing ? "Themes will appear here as reviews are analysed…" : "No themes found for these filters."}
                </p>
              ) : (
                <ThemeChart themes={themes} selected={selection?.theme} onSelect={selectTheme} />
              )}
            </section>
            <PainPoints painPoints={painPoints} onSelect={selectTheme} />
          </div>

          {selection && (
            <div id="drilldown">
              <ThemeDrilldown
                key={`${selection.theme}|${selection.subTheme}`}
                theme={themes.find((t) => t.theme === selection.theme)}
                themeName={selection.theme}
                initialSubTheme={selection.subTheme}
                filters={filters}
                onClose={() => setSelection(null)}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}

function filtersActive(filters) {
  return Object.values(filters).some(Boolean);
}
