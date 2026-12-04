from django.urls import path

from . import views

urlpatterns = [
    # Fixed by the assignment (exact paths).
    path("health", views.health),
    path("import", views.import_csv),
    path("export/labels.csv", views.export_labels),
    # Used by the React dashboard.
    path("analytics/overview", views.overview),
    path("analytics/themes", views.themes),
    path("analytics/pain-points", views.pain_points),
    path("themes/<path:theme_name>/reviews", views.theme_reviews),
    path("jobs/<int:job_id>", views.job_detail),
]
