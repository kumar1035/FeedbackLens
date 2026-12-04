from rest_framework import serializers

from .models import AnalysisJob, Review, ThemeAssignment


class ThemeAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ThemeAssignment
        fields = ["theme", "sub_theme", "sentiment"]


class ReviewSerializer(serializers.ModelSerializer):
    # All labels of the review, so the UI can show every theme badge.
    assignments = ThemeAssignmentSerializer(many=True, read_only=True)

    class Meta:
        model = Review
        fields = ["review_id", "date", "city", "platform", "rating", "review_text",
                  "overall_sentiment", "assignments"]


class AnalysisJobSerializer(serializers.ModelSerializer):
    progress_percent = serializers.SerializerMethodField()

    class Meta:
        model = AnalysisJob
        fields = ["id", "status", "total_reviews", "processed_reviews", "progress_percent",
                  "error_message", "created_at", "updated_at"]

    def get_progress_percent(self, job):
        if not job.total_reviews:
            return 0
        return round(100 * job.processed_reviews / job.total_reviews)
