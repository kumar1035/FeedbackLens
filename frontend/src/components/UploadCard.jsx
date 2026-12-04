import { useState } from "react";
import { uploadCsv } from "../api.js";

export default function UploadCard({ onUploaded }) {
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null); // { type: "success" | "error", text }

  async function handleUpload(event) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setMessage(null);
    try {
      const data = await uploadCsv(file);
      setMessage({ type: "success", text: `Imported ${data.job.total_reviews} reviews. Analysis has started.` });
      onUploaded();
    } catch (e) {
      setMessage({ type: "error", text: e.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card upload" onSubmit={handleUpload}>
      <div>
        <strong>Upload reviews</strong>
        <div className="hint">CSV columns: review_id, date, city, platform, rating, review_text (max 1,000 rows)</div>
      </div>
      <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files[0] || null)} />
      <button type="submit" disabled={!file || busy}>
        {busy ? "Uploading…" : "Upload"}
      </button>
      {message && <div className={`upload-msg ${message.type}`}>{message.text}</div>}
    </form>
  );
}
