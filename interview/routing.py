from django.urls import path

from interview.consumers import InterviewConsumer

websocket_urlpatterns = [
    path("ws/interview/<uuid:session_id>/", InterviewConsumer.as_asgi()),
]
