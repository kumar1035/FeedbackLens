from django.db import models

SENTIMENT_CHOICES = [
    ("positive", "Positive"),
    ("negative", "Negative"),
    ("neutral", "Neutral"),
]


class AnalysisJob(models.Model):
    """One CSV import = one job. The background worker picks up pending jobs."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STATUS_CHOICES = [(PENDING, "Pending"), (RUNNING, "Running"), (COMPLETED, "Completed"), (FAILED, "Failed")]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    total_reviews = models.PositiveIntegerField(default=0)
    processed_reviews = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default="")
    # Themes/sub-themes Gemini discovered from this job's reviews (step 1 of the pipeline).
    taxonomy = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Job {self.id} ({self.status})"


class Review(models.Model):
    """One customer review, stored exactly as it was in the CSV."""

    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    ANALYSIS_STATUS_CHOICES = [(PENDING, "Pending"), (DONE, "Done"), (FAILED, "Failed")]

    review_id = models.CharField(max_length=64, unique=True)
    date = models.DateField()
    city = models.CharField(max_length=100, db_index=True)
    platform = models.CharField(max_length=50, db_index=True)
    rating = models.PositiveSmallIntegerField(db_index=True)
    review_text = models.TextField(blank=True)

    job = models.ForeignKey(AnalysisJob, on_delete=models.SET_NULL, null=True, related_name="reviews")
    analysis_status = models.CharField(max_length=10, choices=ANALYSIS_STATUS_CHOICES, default=PENDING, db_index=True)
    analysis_attempts = models.PositiveSmallIntegerField(default=0)

    # Optional: overall sentiment from CardiffNLP RoBERTa (independent of the per-theme sentiment).
    overall_sentiment = models.CharField(max_length=10, choices=SENTIMENT_CHOICES, null=True, blank=True)
    overall_sentiment_score = models.FloatField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["review_id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="rating_between_1_and_5"),
        ]

    def __str__(self):
        return self.review_id


class ThemeAssignment(models.Model):
    """One (review, theme, sub-theme, sentiment) label. A review can have many."""

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="assignments")
    theme = models.CharField(max_length=100, db_index=True)
    sub_theme = models.CharField(max_length=100)
    sentiment = models.CharField(max_length=10, choices=SENTIMENT_CHOICES)
    confidence = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["review__review_id", "id"]
        constraints = [
            # One label per theme per review (matches the export format: one row per review-theme).
            models.UniqueConstraint(fields=["review", "theme"], name="unique_theme_per_review"),
        ]
        indexes = [
            models.Index(fields=["theme", "sub_theme"]),
            models.Index(fields=["sentiment"]),
        ]

    def __str__(self):
        return f"{self.review_id}: {self.theme} / {self.sub_theme} ({self.sentiment})"
