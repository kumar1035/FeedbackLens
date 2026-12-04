import csv

from django.conf import settings
from django.db import DatabaseError, connection
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .importer import CSVImportError, import_reviews
from .models import AnalysisJob, Review, ThemeAssignment
from .serializers import AnalysisJobSerializer, ReviewSerializer

NONE = "NONE"


# ---- Helpers -----------------------------------------------------------------------------
def filter_reviews(queryset, params, prefix=""):
    """Apply the dashboard filters (?city=&platform=&rating=) to a Review or ThemeAssignment queryset.
    prefix='review__' when filtering ThemeAssignment rows by their review's fields."""
    for field in ["city", "platform", "rating"]:
        value = params.get(field)
        if value:
            queryset = queryset.filter(**{prefix + field: value})
    return queryset


def labelled_assignments(params):
    """Assignments of fully classified reviews, with the request's filters applied."""
    qs = ThemeAssignment.objects.filter(review__analysis_status=Review.DONE)
    return filter_reviews(qs, params, prefix="review__")


def sentiment_counts():
    """Reusable Count() expressions: how many assignments are positive/negative/neutral."""
    return {
        "positive": Count("id", filter=Q(sentiment="positive")),
        "negative": Count("id", filter=Q(sentiment="negative")),
        "neutral": Count("id", filter=Q(sentiment="neutral")),
    }


# ---- Required endpoints ----------------------------------------------------------------
@api_view(["GET"])
def health(request):
    try:
        connection.ensure_connection()
    except DatabaseError:
        return Response({"status": "database unavailable"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"status": "ok", "llm_configured": settings.LLM_CONFIGURED})


@api_view(["POST"])
@parser_classes([MultiPartParser])
def import_csv(request):
    uploaded = request.FILES.get("file")
    if uploaded is None:
        return Response({"errors": ["Upload a CSV file in the form field named 'file'."]},
                        status=status.HTTP_400_BAD_REQUEST)
    try:
        job = import_reviews(uploaded)
    except CSVImportError as e:
        return Response({"errors": e.errors}, status=status.HTTP_400_BAD_REQUEST)
    # The worker process picks the job up; we do not wait for Gemini here.
    return Response({"job": AnalysisJobSerializer(job).data, "llm_configured": settings.LLM_CONFIGURED},
                    status=status.HTTP_201_CREATED)


@api_view(["GET"])
def export_labels(request):
    total = Review.objects.count()
    pending = Review.objects.filter(analysis_status=Review.PENDING).count()
    if total == 0 or pending > 0:
        return Response({"status": "processing" if total else "no reviews imported",
                         "total_reviews": total, "pending_reviews": pending},
                        status=status.HTTP_202_ACCEPTED)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="labels.csv"'
    writer = csv.writer(response)
    writer.writerow(["review_id", "theme", "sub_theme", "sentiment"])
    rows = (ThemeAssignment.objects.filter(review__analysis_status=Review.DONE)
            .order_by("review__review_id", "theme")
            .values_list("review__review_id", "theme", "sub_theme", "sentiment"))
    for row in rows:
        writer.writerow(row)
    return response


# ---- Dashboard endpoints -------------------------------------------------------------
@api_view(["GET"])
def overview(request):
    reviews = filter_reviews(Review.objects.all(), request.query_params)
    assignments = labelled_assignments(request.query_params).exclude(theme=NONE)
    counts = assignments.aggregate(**sentiment_counts())
    latest_job = AnalysisJob.objects.order_by("-id").first()
    return Response({
        "total_reviews": reviews.count(),
        "analysed_reviews": reviews.filter(analysis_status=Review.DONE).count(),
        "no_topic_reviews": labelled_assignments(request.query_params).filter(theme=NONE).count(),
        "themes_discovered": assignments.values("theme").distinct().count(),
        **counts,
        "latest_job": AnalysisJobSerializer(latest_job).data if latest_job else None,
        "llm_configured": settings.LLM_CONFIGURED,
        "llm_model": settings.LLM_MODEL,
        # Values for the filter dropdowns (always unfiltered).
        "filter_options": {
            "cities": list(Review.objects.order_by("city").values_list("city", flat=True).distinct()),
            "platforms": list(Review.objects.order_by("platform").values_list("platform", flat=True).distinct()),
            "ratings": list(Review.objects.order_by("rating").values_list("rating", flat=True).distinct()),
        },
    })


@api_view(["GET"])
def themes(request):
    assignments = labelled_assignments(request.query_params).exclude(theme=NONE)

    theme_rows = (assignments.values("theme")
                  .annotate(review_count=Count("review", distinct=True), **sentiment_counts())
                  .order_by("-review_count", "theme"))
    sub_rows = (assignments.values("theme", "sub_theme")
                .annotate(review_count=Count("review", distinct=True), **sentiment_counts())
                .order_by("-review_count", "sub_theme"))

    subs_by_theme = {}
    for row in sub_rows:
        subs_by_theme.setdefault(row.pop("theme"), []).append(row)
    result = [{**row, "sub_themes": subs_by_theme.get(row["theme"], [])} for row in theme_rows]
    return Response({"themes": result})


@api_view(["GET"])
def theme_reviews(request, theme_name):
    """Original reviews behind a theme. Optional ?sub_theme=&sentiment= plus the usual filters."""
    matching = ThemeAssignment.objects.filter(theme=theme_name)
    if request.query_params.get("sub_theme"):
        matching = matching.filter(sub_theme=request.query_params["sub_theme"])
    if request.query_params.get("sentiment"):
        matching = matching.filter(sentiment=request.query_params["sentiment"])

    reviews = Review.objects.filter(id__in=matching.values("review_id"), analysis_status=Review.DONE)
    reviews = filter_reviews(reviews, request.query_params).prefetch_related("assignments").order_by("-date", "review_id")
    return Response({"theme": theme_name, "count": reviews.count(),
                     "reviews": ReviewSerializer(reviews[:500], many=True).data})


@api_view(["GET"])
def pain_points(request):
    """Top customer pain points: sub-themes with the most negative mentions (computed in PostgreSQL)."""
    limit = int(request.query_params.get("limit", 5))
    rows = (labelled_assignments(request.query_params).exclude(theme=NONE)
            .values("theme", "sub_theme")
            .annotate(negative_count=Count("id", filter=Q(sentiment="negative")), total_mentions=Count("id"))
            .filter(negative_count__gt=0)
            .order_by("-negative_count", "sub_theme")[:limit])
    return Response({"pain_points": [
        {**row, "negative_percent": round(100 * row["negative_count"] / row["total_mentions"])} for row in rows
    ]})


@api_view(["GET"])
def job_detail(request, job_id):
    job = get_object_or_404(AnalysisJob, id=job_id)
    return Response(AnalysisJobSerializer(job).data)
