from django.urls import path

from interview.views import (
    dashboard_view,
    interview_view,
    start_interview_view,
    upload_view,
)

urlpatterns = [
    path("", upload_view, name="upload"),
    path("interview/<uuid:session_id>/", interview_view, name="interview"),
    path(
        "start-interview/<uuid:resume_id>/",
        start_interview_view,
        name="start_interview",
    ),
    path("dashboard/<uuid:session_id>/", dashboard_view, name="dashboard"),
]
