"""All Gemini calls live in this file.

Two steps:
  1. discover_taxonomy(): Gemini reads ALL review texts once and proposes themes + sub-themes.
     Nothing is hard-coded: the theme list comes from the data.
  2. classify_batch(): Gemini labels a batch of reviews (theme, sub_theme, sentiment per topic),
     using the discovered taxonomy so names stay consistent across batches.

Every response is JSON constrained by a schema AND re-validated with pydantic before use.
"""
import json
import logging
import time
from typing import Literal

from django.conf import settings
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

# If LLM_MODEL is not available for the key (HTTP 404), we fall back to these, in order.
FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-flash-latest"]
MAX_ATTEMPTS = 5
BACKOFF_SECONDS = [5, 15, 30, 60]


# ---- Output schemas (also used for validation) ----------------------------------------
class Topic(BaseModel):
    theme: str
    sub_theme: str
    sentiment: Literal["positive", "negative", "neutral"]


class ReviewLabels(BaseModel):
    review_id: str
    topics: list[Topic]


class BatchResult(BaseModel):
    results: list[ReviewLabels]


class ThemeDefinition(BaseModel):
    theme: str
    sub_themes: list[str]


class Taxonomy(BaseModel):
    themes: list[ThemeDefinition]


class LLMError(Exception):
    """Temporary problem that survived all retries (rate limit, timeout, bad JSON...)."""


class FatalLLMError(Exception):
    """Problem that retrying will not fix (missing/invalid key, bad request)."""


# ---- Low-level Gemini call with retries ------------------------------------------------
_client = None
_active_model = None


def _get_client():
    global _client, _active_model
    if not settings.GEMINI_API_KEY:
        raise FatalLLMError("GEMINI_API_KEY is not set, so AI analysis cannot run.")
    if _client is None:
        from google import genai
        from google.genai import types

        _client = genai.Client(api_key=settings.GEMINI_API_KEY,
                               http_options=types.HttpOptions(timeout=180_000))
        _active_model = settings.LLM_MODEL
    return _client


def _switch_to_fallback_model():
    """Called on HTTP 404 (unknown model). Returns True if there is another model to try."""
    global _active_model
    for model in FALLBACK_MODELS:
        if model != _active_model and model != settings.LLM_MODEL:
            log.warning("Model %s not available, falling back to %s", _active_model, model)
            _active_model = model
            return True
    return False


def generate_json(prompt, schema):
    """Send a prompt to Gemini and return a validated pydantic object of type `schema`."""
    from google.genai import errors as genai_errors
    from google.genai import types

    client = _get_client()
    tried_models = set()
    last_error = None
    for attempt in range(MAX_ATTEMPTS):
        model = _active_model
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            # Gemini 3 models are tuned for the default temperature; older ones are steadier at 0.
            temperature=0.0 if model.startswith("gemini-2") else None,
        )
        try:
            response = client.models.generate_content(model=model, contents=prompt, config=config)
            return schema.model_validate_json(response.text or "")
        except genai_errors.APIError as e:
            if e.code == 404 and model not in tried_models:
                tried_models.add(model)
                if _switch_to_fallback_model():
                    continue
            if e.code in (400, 401, 403, 404):
                raise FatalLLMError(f"Gemini rejected the request ({e.code}): {e.message}")
            last_error = e  # 429 rate limit, 5xx server errors -> retry
        except ValidationError as e:
            last_error = e  # malformed / incomplete JSON -> retry
        except Exception as e:  # network errors, timeouts
            last_error = e
        if attempt < MAX_ATTEMPTS - 1:
            wait = BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]
            log.warning("Gemini call failed (%s), retrying in %ss", last_error, wait)
            time.sleep(wait)
    raise LLMError(f"Gemini call failed after {MAX_ATTEMPTS} attempts: {last_error}")


# ---- Step 1: discover themes from the data ---------------------------------------------
TAXONOMY_PROMPT = """You are analysing customer reviews of Zesto, a food-delivery app in India.
Read ALL the reviews below and design a taxonomy of the topics customers talk about.

Rules:
- A THEME is a broad area of the service that one product team would own.
- A SUB-THEME is a specific, recurring aspect within that theme.
- Aim for about 6-10 themes, each with 2-5 sub-themes. Every recurring topic in the reviews must be covered,
  including unusual ones. Do not invent topics that no review mentions.
- Names: short, Title Case, neutral wording (e.g. a sub-theme name should cover both praise and complaints
  about that aspect, not only the complaint).
- Do not create themes for generic feelings ("great app", "uninstalling") or for context such as
  the time of day or which dish was ordered.
- No duplicate or overlapping names.

Reviews:
{reviews}
"""


def discover_taxonomy(review_texts):
    numbered = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(review_texts))
    result = generate_json(TAXONOMY_PROMPT.format(reviews=numbered), Taxonomy)
    return [{"theme": t.theme.strip(), "sub_themes": [s.strip() for s in t.sub_themes if s.strip()]}
            for t in result.themes if t.theme.strip()]


# ---- Step 2: label a batch of reviews --------------------------------------------------
CLASSIFY_PROMPT = """You label customer reviews of Zesto, a food-delivery app in India.

Taxonomy discovered from this dataset (theme: sub-themes):
{taxonomy}

For EVERY review below, list each topic the review actually talks about:
- "theme" and "sub_theme": copy the names from the taxonomy exactly. Only if a review clearly talks about
  something no taxonomy entry covers, create a new short Title Case theme and sub_theme for it.
- A review can have several topics. Use at most one topic per theme (pick the best-fitting sub_theme).
- "sentiment" is how the customer feels about THAT topic only: "positive", "negative" or "neutral".
  Mixed reviews have different sentiments per topic (e.g. "food was cold but delivery was fast" ->
  food negative, delivery positive). Watch for sarcasm ("only 70 minutes, lightning speed" is negative);
  the star rating is a hint, but the text about each topic decides. Use "neutral" only when the topic is
  mentioned without a clear positive or negative feeling.
- Do not add topics for generic praise or complaints ("superb", "fed up", "uninstalling") or for
  context such as time of day or which dish was ordered. Do not guess topics the text does not support.
- If a review has no meaningful content (e.g. "ok", ".", an emoji, gibberish), return exactly one topic:
  theme "NONE", sub_theme "NONE", sentiment "neutral".
- Return exactly one result per review, with the same review_id.

Reviews (JSON):
{reviews}
"""


def format_taxonomy(taxonomy):
    if not taxonomy:
        return "(none yet - create concise theme names)"
    return "\n".join(f"- {t['theme']}: {', '.join(t['sub_themes'])}" for t in taxonomy)


def classify_batch(reviews, taxonomy):
    """reviews: list of Review objects. Returns {review_id: [Topic, ...]} for the reviews Gemini answered."""
    payload = [{"review_id": r.review_id, "rating": r.rating, "text": r.review_text} for r in reviews]
    prompt = CLASSIFY_PROMPT.format(taxonomy=format_taxonomy(taxonomy),
                                    reviews=json.dumps(payload, ensure_ascii=False, indent=0))
    result = generate_json(prompt, BatchResult)
    wanted = {r.review_id for r in reviews}
    # Keep only ids we asked for and that have at least one topic; the rest will be retried.
    return {item.review_id: item.topics for item in result.results
            if item.review_id in wanted and item.topics}
