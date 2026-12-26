from django.urls import path
from .views import health_check
from .views import *
from api.views import RetrievalView


urlpatterns = [
    path("health/", health_check, name="health"),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("auth/google/", GoogleLoginView.as_view(), name="google-login"),
    path(
        "documents/",
        DocumentListCreateView.as_view(),
        name="documents",
    ),
    path(
    "retrieval/",
    RetrievalView.as_view(),
    name="retrieval",
),
    path("rag/", rag_view, name="rag"),

    path(
    "documents/<int:pk>/",
    DocumentDetailView.as_view(),
    name="document-detail",
),
    path(
    "datasets/",
    DatasetListCreateView.as_view(),
    name="datasets",
),
    path(
    "evaluation-cases/",
    EvaluationCaseListCreateView.as_view(),
    name="evaluation-cases",
),
    path(
        "evaluation-runs/",
        EvaluationRunListCreateView.as_view(),
        name="evaluation-run-list-create",
    ),
    path(
        "evaluation-runs/compare/",
        EvaluationRunComparisonView.as_view(),
        name="evaluation-run-comparison",
    ),
    path(
        "evaluation-runs/<int:pk>/",
        EvaluationRunDetailView.as_view(),
        name="evaluation-run-detail",
    ),
    path("test-lab/", TestLabView.as_view(), name="test-lab"),
    path("documents/<int:pk>/chunks/", DocumentChunkListView.as_view(), name="document-chunks"),
    path("ai-insights/", AIInsightsView.as_view(), name="ai-insights"),
    path(
    "calibration/",
    AnswerReliabilityCalibrationView.as_view(),
    name="answer-reliability-calibration",
    ),
]