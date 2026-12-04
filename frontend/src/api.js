// All calls to the Django API go through here. Vite proxies /api to the backend container,
// so the browser never needs the backend URL and never sees the Gemini key.

function toQuery(params = {}) {
  const clean = Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined);
  return clean.length ? "?" + new URLSearchParams(clean).toString() : "";
}

export async function getJSON(path, params) {
  const response = await fetch(`/api/${path}${toQuery(params)}`);
  if (!response.ok) throw new Error(`Request failed (${response.status}) for /api/${path}`);
  return response.json();
}

export async function uploadCsv(file) {
  const form = new FormData();
  form.append("file", file); // field name required by the assignment
  const response = await fetch("/api/import", { method: "POST", body: form });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error((data.errors || [`Upload failed (${response.status})`]).join(" "));
  return data;
}

export const themeReviewsPath = (theme) => `themes/${encodeURIComponent(theme)}/reviews`;
