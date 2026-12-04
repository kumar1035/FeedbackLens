# Zesto – Review Insights Dashboard

An AI-powered dashboard that turns hundreds of customer reviews into themes, sub-themes and sentiment, so a product manager can see in a minute what customers are talking about and what to fix first.

**Stack:** React (Vite) + Recharts · Django REST Framework · PostgreSQL · Google Gemini · Docker Compose
**Results on `data/reviews.csv`:** theme F1 **0.87**, sentiment accuracy **0.99** (details in section 6).

---

## 1. How to run

**Requirements:** Docker Desktop, and a Gemini API key (free at https://aistudio.google.com/apikey).

```bash
cp .env.example .env          # then open .env and set GEMINI_API_KEY=...
docker compose up --build
```

| What | URL |
|---|---|
| Dashboard (UI) | http://localhost:3000 |
| API health check | http://localhost:8000/api/health |

- **Ports:** set with `WEB_PORT` and `API_PORT`, as in the starter. If 3000 is busy, run `WEB_PORT=3001 docker compose up --build` (PowerShell: `$env:WEB_PORT=3001; docker compose up --build`).
- **Migrations:** run automatically when the backend starts. The worker waits until the backend is healthy.
- **No API key:** the app still starts and imports still work. The UI shows *"AI analysis is switched off"* and the export stays at `202`. After adding a key, run `docker compose up -d` so the containers read the new `.env`. (`restart` does not reload `.env`.)
- **Reset all data:** `docker compose down -v`

**Differences from the starter**
- There is one extra service, **`worker`**: the background AI classifier, built from the same image as the backend.
- `LLM_MODEL` defaults to `gemini-2.5-flash`. I could not confirm that `gemini-3.0-flash` exists. If the configured model returns 404, the app falls back automatically to `gemini-2.5-flash`, then `gemini-flash-latest`.

## 2. Quick check that it works

1. Open the dashboard and upload `data/reviews.csv`. You should see *"Imported 300 reviews. Analysis has started."*
2. A progress bar counts up to 300/300 (about 3 minutes in my run). The header then shows **Completed**.
3. Check that the following appear: the summary cards, the theme chart, and Top Customer Pain Points.
4. Click a theme to see its sub-themes and the original reviews. Then try the City / Platform / Rating filters.
5. Export the labels and score them:

```bash
curl -F file=@data/reviews.csv http://localhost:8000/api/import          # or upload in the UI
curl -s http://localhost:8000/api/export/labels.csv > my_labels.csv      # 202 = still working, 200 = CSV
python3 check_labels.py my_labels.csv                                     # Windows: python
```

**Error cases you can try:**
- Upload the same file twice: `400`, "already imported".
- Upload a file with the wrong columns: `400`, "Missing required column(s)".
- Upload with no `file` field: `400`.

## 3. Product

- **User:** Priya, Zesto's product manager. She receives hundreds of app-store reviews a week and cannot read them all.
- **Decision it supports:** which part of the service to fix first, and whether a complaint is real. Every number can be clicked through to the reviews behind it.

**Features**
- CSV upload with validation and clear error messages.
- Live analysis progress: pending, processing, completed or failed, shown as X of N reviews.
- Overview cards: total reviews, themes discovered, and positive / negative / neutral mentions.
- Theme chart: mentions per theme split by sentiment. Click a theme to drill down.
- Drill-down: sub-themes with counts, sentiment filter, and the original reviews. Each review shows its rating, date, city, platform and a sentiment badge for every topic in it.
- Filters for city, platform and rating. They apply to every number on the page.
- Clear empty, loading and error states, including "no LLM key configured".

**My chosen feature: Top Customer Pain Points.** This shows the 5 sub-themes with the most negative mentions, each with its share of negative mentions.
- Why: a PM's first question is "what is hurting us most?", and the theme chart answers that only indirectly.
- One click opens the complaints behind a pain point, so Priya can act on it and trust it.
- The counts come from a PostgreSQL `GROUP BY`, never from the LLM.

**Left out on purpose:** `/api/ask`, trends over time, login/auth, multiple datasets, and manual editing of labels. They didn't fit the 4-hour limit or weren't needed for Priya's core question.

## 4. Architecture

```
React (Vite, :3000) ──/api proxy──> Django REST API (:8000) ──ORM──> PostgreSQL
                                                                        ^
                       worker (python manage.py run_worker) ────────────┘
                              └──> Gemini API (theme discovery + per-topic sentiment)
```

**Data model** (`backend/reviews/models.py`)

| Model | Purpose | Key fields |
|---|---|---|
| `AnalysisJob` | One per import; tracks progress | `status` (pending/running/completed/failed), `total_reviews`, `processed_reviews`, `error_message`, `taxonomy` (JSON of discovered themes) |
| `Review` | The original CSV row | `review_id` (unique), `date`, `city`, `platform`, `rating` (1–5 check constraint), `review_text`, `analysis_status`, `analysis_attempts`, optional `overall_sentiment` |
| `ThemeAssignment` | One label for a review | FK `review`, `theme`, `sub_theme`, `sentiment`; unique on (review, theme) |

A review can have several `ThemeAssignment` rows (multi-topic). A review with no real content gets a single `NONE / NONE / neutral` row.

**API**

| Endpoint | Description |
|---|---|
| `GET /api/health` | `200` when Django and PostgreSQL are ready (`503` if the DB is down) |
| `POST /api/import` | multipart field `file`. Validates columns, dates, ratings, duplicate IDs and the 1,000-row limit. Saves reviews and creates a job. Returns `201` immediately |
| `GET /api/export/labels.csv` | `202` while any review is pending; then `200` CSV `review_id,theme,sub_theme,sentiment`, sorted by review_id, theme |
| `GET /api/analytics/overview` | Totals, sentiment counts, latest job, LLM status, filter options |
| `GET /api/analytics/themes` | Per theme: review count, positive / negative / neutral, sub-theme breakdown |
| `GET /api/analytics/pain-points?limit=5` | Sub-themes with the most negative mentions |
| `GET /api/themes/<theme>/reviews` | Original reviews for a theme (`?sub_theme=&sentiment=`) |
| `GET /api/jobs/<id>` | Job status, counts, progress %, error |

All analytics endpoints accept `?city=&platform=&rating=`. Every statistic is computed in PostgreSQL with the Django ORM.

**Where theme-finding runs: in a background worker, not in the request.** Hundreds of reviews need many LLM calls, so the import returns at once and the worker (`backend/reviews/worker.py`) picks up pending jobs:

1. **Discover the taxonomy.** One Gemini call reads all review texts and proposes themes and sub-themes. Nothing is hard-coded, so new topics in new data get their own names. The taxonomy is saved on the job.
2. **Classify in batches.** Reviews go 20 per call, with 3 calls in parallel, against that taxonomy. Gemini returns JSON constrained by a response schema, and `classifier.py` re-validates it with pydantic (sentiment must be positive/negative/neutral). Gemini can still add a new theme if nothing fits.
3. **Normalise and save.** Spelling variants map to one name ("pricing and offers" → "Pricing & Offers"), and each review keeps one label per theme. Labels are saved in a transaction and the review is marked `done`.
4. **Handle failures.** Rate limits (429), server errors (5xx), timeouts and invalid JSON are retried with backoff. A review Gemini skipped is retried up to 3 times, then marked `failed`; failed reviews are never exported as labelled. A bad key stops the job with a clear message.
5. **Restart safety.** When the worker starts, it resumes interrupted jobs. Labels already saved are kept.

**Project structure**
```
docker-compose.yml        db, backend, worker, frontend
.env.example              every variable the app reads (keys left empty)
check_labels.py, data/    evaluation script and the provided data
backend/
  config/settings.py      env config (GEMINI_API_KEY, LLM_MODEL, batch size...)
  reviews/models.py       AnalysisJob, Review, ThemeAssignment
  reviews/importer.py     CSV validation + saving
  reviews/classifier.py   all Gemini calls: prompts, schemas, retries, model fallback
  reviews/worker.py       background pipeline (process_job, recovery, polling loop)
  reviews/views.py        API endpoints + ORM aggregation
  reviews/serializers.py  model -> JSON
  reviews/sentiment_model.py  optional CardiffNLP RoBERTa
  reviews/tests.py        12 tests, Gemini mocked
  reviews/management/commands/run_worker.py
frontend/src/
  App.jsx, api.js         state, polling, API calls
  components/             ThemeChart, ThemeDrilldown, PainPoints, StatCards, Filters,
                          UploadCard, StatusBanner, Header, SentimentBadge
```

## 5. Models

- **Gemini** (`gemini-2.5-flash`) does the hard part:
  - discovering themes in free text;
  - splitting one review into several topics;
  - **aspect-level sentiment**: "food was cold but delivery was fast" → Food Quality negative, Delivery positive;
  - recognising meaningless reviews and sarcasm (for example, "only 70 minutes, lightning speed" with 1★).
- **CardiffNLP `twitter-roberta-base-sentiment-latest`** (optional) is a RoBERTa model fine-tuned on tweets. It predicts **one overall sentiment per review** (negative / neutral / positive, with a confidence score).
  - It is stored separately in `Review.overall_sentiment` as an independent signal, and is **never** copied onto individual themes.
  - The reason is that one overall label cannot describe a mixed review: that review is "negative" or "neutral" overall but has one positive and one negative aspect.
  - It is off by default because torch adds about 1 GB to the image. To turn it on, set `INSTALL_ROBERTA=true` and `ENABLE_ROBERTA=1`, then rebuild.
  - **It is not tested in this submission.** The app works the same without it.

## 6. How well it works

One run with `gemini-2.5-flash` on the 300 reviews in `data/reviews.csv` took about 3 minutes, with 0 failed reviews:
```
theme precision 0.88  recall 0.85  F1 0.87
sentiment accuracy 0.99 on 378 shared (review, theme) pairs
```

| Discovered theme | Matched to | Overlap F1 |
|---|---|---|
| Delivery and Tracking | Delivery | 1.00 |
| Packaging and Presentation | Packaging | 1.00 |
| NONE | NONE | 1.00 |
| Pricing and Fees | Pricing & Offers | 0.97 |
| Food Quality and Accuracy | Food Quality | 0.85 |
| App Experience and Navigation | App Experience | 0.80 |
| Payment and Refunds | Customer Support | 0.63 |
| Customer Support | Customer Support | 0.57 |

Results vary a little between runs because the taxonomy is rediscovered each time.

**Two cases it gets wrong**
1. **Missing items filed under food.** The taxonomy merged "order accuracy" into *Food Quality and Accuracy*. VAL-00001 ("…the dessert I ordered was never in the bag") became *Food Quality and Accuracy / Portion Size and Completeness* instead of *Order Accuracy / Missing Items*.
2. **Payments and refunds merged, so one topic is lost.** The taxonomy created a single *Payment and Refunds* theme, while the reference labels split refunds (Customer Support) from payments (App Experience). VAL-00003 complains about a refund *and* a pending card payment. Because of the one-label-per-theme rule, only the refund was kept.

Both errors come from the taxonomy step choosing broader themes, not from sentiment. Possible fixes are asking for narrower themes, or allowing two sub-themes per theme.

## 7. Tests

```bash
docker compose exec backend python manage.py test reviews
```
The 12 tests mock Gemini, so they need no key or network. They cover:
- the health endpoint;
- a valid CSV import, wrong columns, a bad rating and a duplicate import;
- several themes on one review, and NONE classification;
- export returning `202` while processing, then the exact CSV header and rows when complete;
- dashboard statistics and filters;
- theme-name normalisation;
- failed LLM calls not being marked as done.

## 8. Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | *(empty)* | Gemini key. Only read on the server, never sent to the browser |
| `LLM_MODEL` | `gemini-2.5-flash` | Gemini model id (falls back automatically on 404) |
| `LLM_BATCH_SIZE` | `20` | Reviews per Gemini call |
| `LLM_CONCURRENCY` | `3` | Parallel Gemini calls |
| `INSTALL_ROBERTA` / `ENABLE_ROBERTA` | `false` / `0` | Optional RoBERTa overall-sentiment model |
| `API_PORT` / `WEB_PORT` | `8000` / `3000` | Host ports |

## 9. Known limitations

- Each review gets at most one sub-theme per theme, so two issues inside the same theme collapse into one label.
- The worker is designed to run as a single instance. Running several workers would need row locking.
- The taxonomy is discovered per import, so theme names can differ between imports.
- RoBERTa is optional and untested.

## 10. AI tools used

- **Claude Code:** implementation help, code generation and debugging.
- **ChatGPT:** understanding the assignment, architecture decisions, technical explanations and interview preparation.

## 11. Next steps with another day

- Tune the prompt with few-shot examples taken from the evaluation errors, or try a dedicated aspect-based sentiment model.
- Stronger theme normalisation: use embedding similarity to merge near-duplicate sub-themes across imports.
- A sturdier job queue: row locking for several workers, a per-batch error log, and a "re-run analysis" button.
- Trends by month, and `/api/ask` with numbers computed by SQL.
