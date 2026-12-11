"""Background classification. Runs in the separate `worker` container (manage.py run_worker).

Flow for one AnalysisJob:
  1. mark job running
  2. discover taxonomy with Gemini (once per job, saved on the job so restarts reuse it)
  3. classify pending reviews in batches (a few batches in parallel threads)
  4. save validated labels; reviews Gemini skipped are retried, up to MAX_REVIEW_ATTEMPTS
  5. optional RoBERTa overall sentiment
  6. mark job completed (or failed if some reviews 
  could not be labelled)
"""
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from django.conf import settings

from django.db import transaction

from . import classifier, sentiment_model
from .models import AnalysisJob, Review, ThemeAssignment

log = logging.getLogger(__name__)
MAX_REVIEW_ATTEMPTS = 3
NONE_LABEL = ("NONE", "NONE", "neutral")


def _key(name):
    """'Pricing & Offers' and 'pricing and offers' -> same key, so names stay consistent."""
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("&", "and"))


class NameNormalizer:
    """Maps theme/sub-theme spellings to one canonical spelling (taxonomy first, then first seen)."""

    def __init__(self, taxonomy):
        self.themes, self.subs = {}, {}
        for t in taxonomy or []:
            self.theme(t["theme"])
            for s in t["sub_themes"]:
                self.sub(t["theme"], s)
        for theme, sub in ThemeAssignment.objects.values_list("theme", "sub_theme").distinct():
            self.sub(self.theme(theme), sub)

    def theme(self, name):
        return self.themes.setdefault(_key(name), name)

    def sub(self, theme, name):
        return self.subs.setdefault((_key(theme), _key(name)), name)


def clean_topics(topics, normalizer):
    """Validated Gemini topics -> list of (theme, sub_theme, sentiment), one per theme, NONE if empty."""
    labels, seen = [], set()
    for t in topics:
        theme, sub = t.theme.strip(), t.sub_theme.strip()
        if not theme or theme.upper() == "NONE":
            continue
        theme = normalizer.theme(theme)
        sub = normalizer.sub(theme, sub or theme)
        if theme in seen:
            continue
        seen.add(theme)
        labels.append((theme, sub, t.sentiment))
    return labels or [NONE_LABEL]


def save_labels(review, labels):
    with transaction.atomic():
        review.assignments.all().delete()  # makes re-processing safe (no duplicates)
        ThemeAssignment.objects.bulk_create([
            ThemeAssignment(review=review, theme=th, sub_theme=sub, sentiment=sent) for th, sub, sent in labels
        ])
        review.analysis_status = Review.DONE
        review.save(update_fields=["analysis_status"])


def _update_progress(job):
    job.processed_reviews = job.reviews.exclude(analysis_status=Review.PENDING).count()
    job.save(update_fields=["processed_reviews", "error_message", "updated_at"])


def process_job(job):
    job.status = AnalysisJob.RUNNING
    job.error_message = ""
    job.save(update_fields=["status", "error_message", "updated_at"])

    try:
        # Reviews with empty text never need the LLM.
        for review in job.reviews.filter(analysis_status=Review.PENDING, review_text=""):
            save_labels(review, [NONE_LABEL])

        if job.taxonomy is None:
            texts = list(job.reviews.exclude(review_text="").values_list("review_text", flat=True))
            try:
                job.taxonomy = classifier.discover_taxonomy(texts) if texts else []
            except classifier.LLMError as e:
                log.warning("Taxonomy discovery failed, continuing without it: %s", e)
                job.taxonomy = []
            job.save(update_fields=["taxonomy", "updated_at"])

        normalizer = NameNormalizer(job.taxonomy)
        while True:
            pending = list(job.reviews.filter(analysis_status=Review.PENDING).order_by("id"))
            if not pending:
                break
            size = settings.LLM_BATCH_SIZE
            batches = [pending[i:i + size] for i in range(0, len(pending), size)]
            # Threads only talk to Gemini; all database writes happen here in the main thread.
            with ThreadPoolExecutor(max_workers=settings.LLM_CONCURRENCY) as pool:
                futures = {pool.submit(classifier.classify_batch, b, job.taxonomy): b for b in batches}
                for future in as_completed(futures):
                    batch = futures[future]
                    try:
                        results = future.result()
                    except classifier.LLMError as e:
                        job.error_message = str(e)[:500]
                        results = {}
                    for review in batch:
                        topics = results.get(review.review_id)
                        if topics:
                            save_labels(review, clean_topics(topics, normalizer))
                        else:
                            review.analysis_attempts += 1
                            if review.analysis_attempts >= MAX_REVIEW_ATTEMPTS:
                                review.analysis_status = Review.FAILED
                            review.save(update_fields=["analysis_attempts", "analysis_status"])
                    _update_progress(job)

        _add_overall_sentiment(job)
    except classifier.FatalLLMError as e:
        job.status = AnalysisJob.FAILED
        job.error_message = str(e)
        job.save(update_fields=["status", "error_message", "updated_at"])
        return job

    failed = job.reviews.filter(analysis_status=Review.FAILED).count()
    job.status = AnalysisJob.FAILED if failed else AnalysisJob.COMPLETED
    job.error_message = f"{failed} review(s) could not be classified." if failed else ""
    _update_progress(job)
    job.save(update_fields=["status", "updated_at"])
    return job


def _add_overall_sentiment(job):
    reviews = list(job.reviews.filter(overall_sentiment__isnull=True))
    if not reviews:
        return
    try:
        predictions = sentiment_model.predict_overall_sentiment([r.review_text for r in reviews])
    except Exception as e:
        log.warning("RoBERTa failed, skipping overall sentiment: %s", e)
        return
    if predictions is None:
        return
    for review, (label, score) in zip(reviews, predictions):
        review.overall_sentiment, review.overall_sentiment_score = label, score
    Review.objects.bulk_update(reviews, ["overall_sentiment", "overall_sentiment_score"])


def recover_interrupted_jobs():
    """On worker start: jobs left 'running' (worker crashed) or 'failed' with unfinished reviews go back
    to 'pending'. Reviews already labelled are kept, so only the remaining ones are processed."""
    for job in AnalysisJob.objects.filter(status__in=[AnalysisJob.RUNNING, AnalysisJob.FAILED]):
        job.reviews.filter(analysis_status=Review.FAILED).update(analysis_status=Review.PENDING, analysis_attempts=0)
        if job.reviews.filter(analysis_status=Review.PENDING).exists():
            job.status = AnalysisJob.PENDING
            job.save(update_fields=["status", "updated_at"])


def run_forever(poll_seconds=2):
    recover_interrupted_jobs()
    log.info("Worker started (model=%s, key configured=%s)", settings.LLM_MODEL, settings.LLM_CONFIGURED)
    while True:
        job = AnalysisJob.objects.filter(status=AnalysisJob.PENDING).order_by("id").first()
        if job is None:
            time.sleep(poll_seconds)
            continue
        if not settings.LLM_CONFIGURED:
            message = "GEMINI_API_KEY is not set, so AI analysis cannot run. Add it to .env and restart."
            if job.error_message != message:
                job.error_message = message
                job.save(update_fields=["error_message", "updated_at"])
            time.sleep(10)
            continue
        log.info("Processing job %s (%s reviews)", job.id, job.total_reviews)
        process_job(job)
        log.info("Job %s finished: %s", job.id, job.status)
