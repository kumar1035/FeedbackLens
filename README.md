# FeedbackLens – AI-Powered Customer Review Analytics

FeedbackLens is an AI-powered customer review analytics platform that helps businesses understand customer feedback at scale. It automatically identifies themes and sub-themes in customer reviews, performs aspect-level sentiment analysis, and presents actionable insights through an interactive dashboard.

Instead of manually reading and categorizing hundreds of reviews, businesses can upload a CSV file and quickly understand what customers appreciate, what problems they experience, and which areas need improvement.

## Tech Stack

- **Frontend:** React, Vite, Recharts
- **Backend:** Python, Django REST Framework
- **Database:** PostgreSQL
- **AI Integration:** Google Gemini API
- **Data Validation:** Pydantic
- **Containerization:** Docker, Docker Compose
- **Optional Sentiment Model:** CardiffNLP RoBERTa

## Key Features

- **CSV Import:** Upload customer reviews with validation for required columns, dates, ratings, and duplicate review IDs.
- **Automatic Theme Discovery:** Dynamically discovers themes and sub-themes from customer feedback.
- **Aspect-Level Sentiment Analysis:** Identifies positive, negative, or neutral sentiment for individual topics within a review.
- **Multi-Topic Classification:** A single review can be associated with multiple themes, each having its own sentiment.
- **Interactive Dashboard:** Displays review statistics, discovered themes, and sentiment distribution.
- **Customer Pain Points:** Identifies the five sub-themes with the highest number of negative mentions.
- **Review Drill-Down:** Explore original customer reviews associated with each theme and sub-theme.
- **Advanced Filtering:** Filter analytics by city, platform, and rating.
- **Background Processing:** Processes large review datasets asynchronously without keeping the import request waiting.
- **CSV Export:** Export classified reviews with their corresponding themes, sub-themes, and sentiment labels.

## Getting Started

### Prerequisites

- Docker Desktop
- Google Gemini API key

Get an API key from [Google AI Studio](https://aistudio.google.com/apikey).

### Installation

1. Clone the repository:

```bash
git clone https://github.com/kumar1035/FeedbackLens.git
cd FeedbackLens
```

2. Create the environment file:

```bash
cp .env.example .env
```

3. Add your Gemini API key to `.env`:

```env
GEMINI_API_KEY=your_api_key_here
```

4. Start the application:

```bash
docker compose up --build
```

### Access the application

| Service | URL |
|---|---|
| Frontend Dashboard | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Health Check | http://localhost:8000/api/health |

Database migrations are executed automatically when the backend starts. The background worker starts separately and processes pending analysis jobs.

### Configuration

The application supports the following environment variables:

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | Empty | API key used for AI-powered analysis |
| `LLM_MODEL` | `gemini-2.5-flash` | Gemini model identifier |
| `LLM_BATCH_SIZE` | `20` | Number of reviews processed per AI request |
| `LLM_CONCURRENCY` | `3` | Number of concurrent classification requests |
| `INSTALL_ROBERTA` | `false` | Whether to install the optional RoBERTa dependency |
| `ENABLE_ROBERTA` | `0` | Whether to enable overall review sentiment prediction |
| `API_PORT` | `8000` | Backend port |
| `WEB_PORT` | `3000` | Frontend port |

The application can start without a Gemini API key, but AI-powered analysis will remain unavailable until a valid key is configured.

## System Architecture

```text
                  React Frontend
                  (Vite + Recharts)
                         |
                         | REST API
                         v
                Django REST Framework
                         |
                         v
                    PostgreSQL
                         ^
                         |
                  Background Worker
                         |
                         v
                   Gemini API
             (Theme Discovery and
              Sentiment Classification)
```

### Application Workflow

1. **Review Upload:** The user uploads a CSV file containing customer reviews.
2. **Data Validation:** The backend checks the file structure, required columns, ratings, dates, and duplicate records.
3. **Database Storage:** Valid reviews are stored in PostgreSQL, and an analysis job is created.
4. **Theme Discovery:** Gemini analyzes the review dataset and identifies relevant themes and sub-themes.
5. **Batch Classification:** Reviews are processed in batches, with each review classified against the discovered taxonomy.
6. **Sentiment Analysis:** Each identified topic receives its own sentiment label: positive, negative, or neutral.
7. **Data Persistence:** The classification results are validated and stored in PostgreSQL.
8. **Dashboard Analytics:** Django ORM queries aggregate the stored results and return statistics to the frontend.
9. **Visualization:** React displays themes, sentiment distribution, customer pain points, and original reviews.

## Database Design

FeedbackLens uses three primary Django models.

| Model | Purpose |
|---|---|
| `AnalysisJob` | Tracks analysis jobs, processing status, progress, errors, and discovered taxonomy |
| `Review` | Stores original customer review information |
| `ThemeAssignment` | Stores theme, sub-theme, and sentiment assigned to each review |

### Relationships

- One analysis job tracks an imported dataset.
- A review can have multiple theme assignments.
- Each theme assignment belongs to one review.
- A unique constraint on `(review, theme)` prevents duplicate theme assignments for the same review.

A review without meaningful content receives a `NONE / NONE / neutral` classification.

## AI-Powered Analysis

### 1. Dynamic Theme Discovery

Gemini analyzes the uploaded customer reviews and identifies common topics.

Themes are not restricted to a predefined list. This allows the application to discover topics based on the actual content of the uploaded dataset.

For example:

- Delivery
  - Late Delivery
  - Order Tracking
- Food Quality
  - Taste
  - Temperature
- Customer Support
  - Refund Issues
  - Response Time

### 2. Batch Classification

After discovering the taxonomy, the application processes reviews in batches.

- Default batch size: 20 reviews.
- Default concurrency: 3 classification requests.
- Structured JSON responses are used for consistent output.
- Pydantic validates the returned classification data.
- Sentiment values are restricted to positive, negative, and neutral.

### 3. Aspect-Level Sentiment Analysis

A single review can express different opinions about different aspects of a service.

For example:

> "The food was cold, but the delivery was very fast."

FeedbackLens can classify this as:

| Theme | Sentiment |
|---|---|
| Food Quality | Negative |
| Delivery | Positive |

This provides more useful insights than assigning only one overall sentiment to the entire review.

### 4. Error Handling and Recovery

The background worker includes:

- Retry handling for rate limits, server errors, timeouts, and invalid responses.
- Backoff between retry attempts.
- Handling for invalid API credentials.
- Recovery of interrupted analysis jobs.
- Preservation of classification results already saved.

## Optional Overall Sentiment Model

FeedbackLens also supports an optional CardiffNLP `twitter-roberta-base-sentiment-latest` model.

This model predicts one overall sentiment label per review:

- Positive
- Negative
- Neutral

The overall sentiment is stored separately from the theme-level sentiment because a review can contain both positive and negative opinions.

This feature is disabled by default. It can be enabled using:

```env
INSTALL_ROBERTA=true
ENABLE_ROBERTA=1
```

The optional RoBERTa integration has not been included in the reported evaluation results.

## Dashboard and Analytics

The dashboard provides an overview of customer feedback through:

- Total number of reviews.
- Number of discovered themes.
- Positive, negative, and neutral mentions.
- Theme-wise sentiment distribution.
- Sub-theme breakdown.
- Top five customer pain points.
- Original reviews associated with selected themes.

### Top Customer Pain Points

One important feature is the identification of the five sub-themes with the highest number of negative mentions.

The application calculates these results using PostgreSQL aggregation through Django ORM rather than asking the LLM to generate the statistics.

This makes the reported counts traceable to the stored review classifications.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Checks backend and database availability |
| POST | `/api/import` | Uploads and validates a CSV file |
| GET | `/api/export/labels.csv` | Exports classified review labels |
| GET | `/api/analytics/overview` | Returns dashboard summary statistics |
| GET | `/api/analytics/themes` | Returns theme-wise analytics |
| GET | `/api/analytics/pain-points?limit=5` | Returns the most frequent negative sub-themes |
| GET | `/api/themes/<theme>/reviews` | Returns reviews associated with a theme |
| GET | `/api/jobs/<id>` | Returns analysis job status and progress |

Analytics endpoints support filtering through:

```text
?city=&platform=&rating=
```

Statistics are calculated using PostgreSQL queries through Django ORM.

## Project Structure

```text
FeedbackLens/
│
├── docker-compose.yml
├── .env.example
├── check_labels.py
│
├── data/
│   └── reviews.csv
│
├── backend/
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   │
│   └── reviews/
│       ├── models.py
│       ├── importer.py
│       ├── classifier.py
│       ├── worker.py
│       ├── views.py
│       ├── serializers.py
│       ├── sentiment_model.py
│       ├── tests.py
│       │
│       └── management/
│           └── commands/
│               └── run_worker.py
│
└── frontend/
    └── src/
        ├── App.jsx
        ├── api.js
        └── components/
            ├── ThemeChart
            ├── ThemeDrilldown
            ├── PainPoints
            ├── StatCards
            ├── Filters
            ├── UploadCard
            ├── StatusBanner
            ├── Header
            └── SentimentBadge
```

## Evaluation Results

On one evaluation run using the 300 reviews in `data/reviews.csv`, the application achieved:

| Metric | Result |
|---|---:|
| Theme Precision | 0.88 |
| Theme Recall | 0.85 |
| Theme F1 Score | 0.87 |
| Sentiment Accuracy | 0.99 |

Sentiment accuracy was measured on 378 shared `(review, theme)` pairs.

The results represent one evaluation run and may vary because the theme taxonomy is dynamically discovered for each import.

### Evaluation Summary

| Discovered Theme | Matched Reference Theme | Overlap F1 |
|---|---|---:|
| Delivery and Tracking | Delivery | 1.00 |
| Packaging and Presentation | Packaging | 1.00 |
| Pricing and Fees | Pricing & Offers | 0.97 |
| Food Quality and Accuracy | Food Quality | 0.85 |
| App Experience and Navigation | App Experience | 0.80 |
| Payment and Refunds | Customer Support | 0.63 |
| Customer Support | Customer Support | 0.57 |

The evaluation script compares predicted labels with reference labels using review-level overlap and calculates theme precision, recall, F1, and sentiment accuracy.

## Running Tests

Run the backend test suite using:

```bash
docker compose exec backend python manage.py test reviews
```

The tests use mocked Gemini responses and cover:

- API health checks.
- Valid and invalid CSV imports.
- Missing columns and invalid ratings.
- Duplicate imports.
- Multiple theme assignments.
- Meaningless review classification.
- CSV export behavior.
- Dashboard statistics and filtering.
- Theme-name normalization.
- Failed AI requests and job handling.

## Known Limitations

- Each review can have at most one sub-theme per theme. Multiple issues within the same theme may therefore be combined.
- The background worker is designed for a single running instance. Multiple workers would require additional database locking.
- Themes are discovered independently for each import, so theme names may vary between datasets.
- The optional RoBERTa overall-sentiment integration has not been evaluated as part of the reported results.
- AI-generated classifications can occasionally merge related topics or assign a review to a broader theme than expected.

## Future Improvements

- Improve theme consistency across different datasets using embedding-based similarity.
- Support multiple sub-themes under the same theme for a single review.
- Add trend analysis to track customer sentiment over time.
- Introduce manual review and correction of AI-generated labels.
- Add stronger job coordination to support multiple background workers.
- Provide natural-language querying over analytics with results computed from database data.




cd C:\Users\kumar\Downloads\candidate_pack\candidate_pack
.\start.ps1