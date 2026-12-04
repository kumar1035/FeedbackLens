"""Run: docker compose exec backend python manage.py test
Gemini is always mocked: no API key or network needed."""
import csv
import io
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from . import classifier, worker
from .classifier import Topic
from .models import AnalysisJob, Review, ThemeAssignment

HEADER = "review_id,date,city,platform,rating,review_text\n"
VALID_CSV = HEADER + (
    'R-1,2026-07-20,Pune,android,2,"The food was cold, but the delivery was very fast."\n'
    "R-2,2026-07-21,Delhi,ios,3,ok\n"
)


def upload(client, content, name="reviews.csv"):
    return client.post("/api/import", {"file": SimpleUploadedFile(name, content.encode(), "text/csv")})


def fake_classify(reviews, taxonomy):
    """Stands in for Gemini: returns a fixed answer per review text."""
    answers = {
        "The food was cold, but the delivery was very fast.": [
            Topic(theme="Food Quality", sub_theme="Food Temperature", sentiment="negative"),
            Topic(theme="Delivery", sub_theme="Delivery Speed", sentiment="positive"),
        ],
        "ok": [Topic(theme="NONE", sub_theme="NONE", sentiment="neutral")],
    }
    return {r.review_id: answers[r.review_text] for r in reviews}


FAKE_TAXONOMY = [{"theme": "Food Quality", "sub_themes": ["Food Temperature"]},
                 {"theme": "Delivery", "sub_themes": ["Delivery Speed"]}]


@override_settings(GEMINI_API_KEY="test-key", LLM_CONFIGURED=True)
@mock.patch.object(classifier, "discover_taxonomy", return_value=FAKE_TAXONOMY)
@mock.patch.object(classifier, "classify_batch", side_effect=fake_classify)
class PipelineTests(TestCase):
    def run_job(self):
        upload(self.client, VALID_CSV)
        return worker.process_job(AnalysisJob.objects.get())

    def test_multiple_themes_for_one_review(self, *_):
        job = self.run_job()
        self.assertEqual(job.status, AnalysisJob.COMPLETED)
        labels = set(ThemeAssignment.objects.filter(review__review_id="R-1")
                     .values_list("theme", "sub_theme", "sentiment"))
        self.assertEqual(labels, {("Food Quality", "Food Temperature", "negative"),
                                  ("Delivery", "Delivery Speed", "positive")})

    def test_meaningless_review_gets_none(self, *_):
        self.run_job()
        labels = list(ThemeAssignment.objects.filter(review__review_id="R-2")
                      .values_list("theme", "sub_theme", "sentiment"))
        self.assertEqual(labels, [("NONE", "NONE", "neutral")])

    def test_export_csv_when_complete(self, *_):
        self.run_job()
        response = self.client.get("/api/export/labels.csv")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        rows = list(csv.reader(io.StringIO(response.content.decode())))
        self.assertEqual(rows[0], ["review_id", "theme", "sub_theme", "sentiment"])
        self.assertEqual(rows[1:], [
            ["R-1", "Delivery", "Delivery Speed", "positive"],
            ["R-1", "Food Quality", "Food Temperature", "negative"],
            ["R-2", "NONE", "NONE", "neutral"],
        ])

    def test_dashboard_statistics_come_from_database(self, *_):
        self.run_job()
        overview = self.client.get("/api/analytics/overview").json()
        self.assertEqual(overview["total_reviews"], 2)
        self.assertEqual(overview["themes_discovered"], 2)  # NONE is not a theme
        self.assertEqual((overview["positive"], overview["negative"]), (1, 1))
        pains = self.client.get("/api/analytics/pain-points").json()["pain_points"]
        self.assertEqual(pains[0]["sub_theme"], "Food Temperature")
        # Filters change the numbers: no reviews from Delhi have real themes.
        delhi = self.client.get("/api/analytics/themes", {"city": "Delhi"}).json()
        self.assertEqual(delhi["themes"], [])

    def test_theme_names_are_normalised(self, mock_classify, *_):
        mock_classify.side_effect = lambda reviews, tax: {
            r.review_id: [Topic(theme="food quality", sub_theme="food temperature", sentiment="negative")]
            for r in reviews}
        self.run_job()
        self.assertEqual(set(ThemeAssignment.objects.values_list("theme", flat=True)), {"Food Quality"})

    def test_failed_llm_calls_are_not_marked_done(self, mock_classify, *_):
        mock_classify.side_effect = classifier.LLMError("rate limited")
        job = self.run_job()
        self.assertEqual(job.status, AnalysisJob.FAILED)
        self.assertFalse(Review.objects.filter(analysis_status=Review.DONE).exists())
        self.assertFalse(ThemeAssignment.objects.exists())


class ImportAndHealthTests(TestCase):
    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_import_valid_csv(self):
        response = upload(self.client, VALID_CSV)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Review.objects.count(), 2)
        job = AnalysisJob.objects.get()
        self.assertEqual((job.status, job.total_reviews), (AnalysisJob.PENDING, 2))
        self.assertEqual(Review.objects.get(review_id="R-1").rating, 2)

    def test_import_invalid_columns(self):
        response = upload(self.client, "id,text\n1,hello\n")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Missing required column", response.json()["errors"][0])
        self.assertEqual(Review.objects.count(), 0)

    def test_import_bad_rating(self):
        response = upload(self.client, HEADER + "R-1,2026-07-20,Pune,android,9,hello\n")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_import_rejected(self):
        upload(self.client, VALID_CSV)
        response = upload(self.client, VALID_CSV)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Review.objects.count(), 2)

    def test_export_returns_202_while_processing(self):
        self.assertEqual(self.client.get("/api/export/labels.csv").status_code, 202)  # nothing imported
        upload(self.client, VALID_CSV)
        self.assertEqual(self.client.get("/api/export/labels.csv").status_code, 202)  # not classified yet
