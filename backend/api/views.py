from django.shortcuts import render
from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    ChunkSerializer,
    DatasetSerializer,
    EvaluationCaseSerializer,
    RunConfigurationSerializer,
    EvaluationRunSerializer,
)
from rest_framework.permissions import IsAuthenticated,AllowAny
import os
from django.contrib.auth.models import User
from django.db import IntegrityError,transaction
from google.auth.transport import requests
from google.oauth2 import id_token
from rest_framework_simplejwt.tokens import RefreshToken
import hashlib
from rest_framework.parsers import MultiPartParser, FormParser
from rag.models import Dataset, Document, DocumentVersion
from .services.ingestion_service import start_document_ingestion
from api.services.retrieval_service import retrieve_chunks 
from api.services.ai_insights_service import run_ai_insights
from rest_framework.decorators import api_view, permission_classes
from api.services.rag_service import run_rag
from rest_framework.exceptions import NotFound
from django.shortcuts import render, get_object_or_404
from rag.models import (
    Dataset,
    Document,
    DocumentVersion,
    EvaluationCase,
    RunConfiguration,
    EvaluationRun,
)
from api.services.evaluation_runner_service import run_evaluation
from api.services.experiment_comparison_service import (
    compare_evaluation_runs,
    analyze_metric_comparison,
)
from rest_framework.generics import RetrieveAPIView
from api.services.test_lab_service import run_single_test

def health_check(request):
    return JsonResponse({
        "status": "ok",
        "service": "raglab-api",
    })


class RegisterView(APIView):

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.save()

            return Response(
                {
                    "message": "Account created successfully.",
                    "user": {
                        "id": user.id,
                        "username": user.username,
                        "email": user.email,
                    },
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        return Response({
            "id": user.id,
            "username": user.username,
            "email": user.email,
        })

class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer

class GoogleLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        credential = request.data.get("credential")

        if not credential:
            return Response(
                {"error": "Google credential is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            google_user = id_token.verify_oauth2_token(
                credential,
                requests.Request(),
                os.getenv("GOOGLE_CLIENT_ID"),
            )

        except ValueError:
            return Response(
                {"error": "Invalid Google credential."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        email = google_user.get("email")
        email_verified = google_user.get("email_verified", False)

        if not email or not email_verified:
            return Response(
                {"error": "Google email is not verified."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.filter(email=email).first()

        if not user:
            username_base = email.split("@")[0]
            username = username_base
            counter = 1

            while User.objects.filter(username=username).exists():
                username = f"{username_base}{counter}"
                counter += 1

            user = User.objects.create_user(
                username=username,
                email=email,
            )

            user.set_unusable_password()
            user.save()

        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                },
            },
            status=status.HTTP_200_OK,
        )


class DocumentListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        documents = (
            Document.objects
            .prefetch_related("versions__chunks")
            .order_by("-created_at")
        )

        serializer = DocumentSerializer(documents, many=True)

        return Response(serializer.data)


    def post(self, request):
        uploaded_file = request.FILES.get("file")

        if not uploaded_file:
            return Response(
                {"detail": "No file was uploaded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        filename = uploaded_file.name

        if "." not in filename:
            return Response(
                {"detail": "File must have an extension."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        extension = filename.rsplit(".", 1)[-1].lower()

        allowed_types = {
            "txt": "txt",
            "md": "md",
            "markdown": "md",
        }

        if extension not in allowed_types:
            return Response(
                {
                    "detail": (
                        "Unsupported file type. "
                        "Only TXT and Markdown files are supported."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_content = uploaded_file.read()

        content_hash = hashlib.sha256(file_content).hexdigest()
        source_type = allowed_types[extension]

        # Check whether this document already exists
        document = (
            Document.objects
            .filter(source_name=filename)
            .first()
        )

        if document:
            # Check whether this exact content already exists
            existing_version = (
                document.versions
                .filter(content_hash=content_hash)
                .first()
            )

            if existing_version:
                serializer = DocumentSerializer(document)

                return Response(
                    {
                        "detail": "Document already exists.",
                        "document": serializer.data,
                        "version_id": existing_version.id,
                    },
                    status=status.HTTP_200_OK,
                )

        # Create a new document if this filename has never been uploaded
        if not document:
            document = Document.objects.create(
                source_name=filename,
                source_type=source_type,
            )

        # New content for an existing document = new version
        document_version = DocumentVersion.objects.create(
            document=document,
            content_hash=content_hash,
            processing_status="pending",
        )

        start_document_ingestion(
            document_version,
            file_content,
        )

        serializer = DocumentSerializer(document)

        return Response(
            serializer.data,
            status=status.HTTP_202_ACCEPTED,
        )

class RetrievalView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):
        query = request.data.get("query")
        top_k = request.data.get("top_k", 5)

        if not query or not query.strip():
            return Response(
                {"detail": "Query is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = int(top_k)

            if top_k < 1 or top_k > 50:
                return Response(
                    {"detail": "top_k must be between 1 and 50."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        except (TypeError, ValueError):
            return Response(
                {"detail": "top_k must be a valid integer."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = retrieve_chunks(
            query=query,
            top_k=top_k,
        )

        response_results = []

        for index, result in enumerate(results, start=1):
            chunk = result["chunk"]

            response_results.append({
                "rank": index,
                "score": round(result["score"], 4),
                "document": chunk.document_version.document.source_name,
                "document_id": chunk.document_version.document.id,
                "chunk_id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
            })

        return Response({
            "query": query,
            "top_k": top_k,
            "results": response_results,
        })

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def rag_view(request):
    query = request.data.get("query", "").strip()
    top_k = request.data.get("top_k", 5)
    strategy = request.data.get("strategy", "semantic")
    rerank = request.data.get("rerank", False)

    if not query:
        return Response(
            {"detail": "Query is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        top_k = int(top_k)

        if top_k <= 0:
            return Response(
                {"detail": "top_k must be greater than 0."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = run_rag(
            query,
            top_k=top_k,
            strategy=strategy,
            rerank=rerank,
        )

        return Response(result)

    except Exception as error:
        return Response(
            {"detail": str(error)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class DocumentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        document = get_object_or_404(
            Document.objects.prefetch_related("versions__chunks"),
            pk=pk,
        )

        versions = document.versions.order_by("-created_at")

        return Response({
            "document": DocumentSerializer(document).data,
            "versions": DocumentVersionSerializer(
                versions,
                many=True,
            ).data,
        })

    def delete(self, request, pk):
        document = get_object_or_404(Document, pk=pk)
        document.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)




class DocumentChunkListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        document = get_object_or_404(Document, pk=pk)

        latest_version = (
            document.versions
            .order_by("-created_at")
            .first()
        )

        if not latest_version:
            return Response({
                "document_id": document.id,
                "version_id": None,
                "status": "pending",
                "chunks": [],
            })

        if latest_version.processing_status != "ready":
            return Response({
                "document_id": document.id,
                "version_id": latest_version.id,
                "status": latest_version.processing_status,
                "chunks": [],
            })

        chunks = latest_version.chunks.order_by("chunk_index")

        return Response({
            "document_id": document.id,
            "version_id": latest_version.id,
            "status": latest_version.processing_status,
            "total_chunks": chunks.count(),
            "chunks": ChunkSerializer(
                chunks,
                many=True,
            ).data,
        })

class DatasetListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        datasets = Dataset.objects.order_by("-created_at")

        serializer = DatasetSerializer(
            datasets,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        serializer = DatasetSerializer(data=request.data)

        if serializer.is_valid():
            dataset = serializer.save()

            return Response(
                DatasetSerializer(dataset).data,
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )


class EvaluationCaseListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        dataset_id = request.query_params.get("dataset")

        cases = EvaluationCase.objects.order_by("id")

        if dataset_id:
            cases = cases.filter(dataset_id=dataset_id)

        serializer = EvaluationCaseSerializer(
            cases,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        serializer = EvaluationCaseSerializer(
            data=request.data
        )

        if serializer.is_valid():
            evaluation_case = serializer.save()

            return Response(
                EvaluationCaseSerializer(evaluation_case).data,
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )


class RunConfigurationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        configurations = RunConfiguration.objects.order_by("-created_at")

        serializer = RunConfigurationSerializer(
            configurations,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        serializer = RunConfigurationSerializer(
            data=request.data
        )

        if serializer.is_valid():
            configuration = serializer.save()

            return Response(
                RunConfigurationSerializer(configuration).data,
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

class EvaluationRunListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        runs = (
            EvaluationRun.objects
            .select_related("dataset", "configuration")
            .prefetch_related("metric_results", "query_results")
            .order_by("-created_at")
        )

        serializer = EvaluationRunSerializer(
            runs,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        serializer = EvaluationRunSerializer(
            data=request.data
        )

        if serializer.is_valid():
            evaluation_run = serializer.save()

            return Response(
                EvaluationRunSerializer(evaluation_run).data,
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

class EvaluationRunDetailView(RetrieveAPIView):
    queryset = (
        EvaluationRun.objects
        .select_related(
            "dataset",
            "configuration",
        )
        .prefetch_related(
            "metric_results",
            "query_results",
            "query_results__retrieved_passages",
        )
    )

    serializer_class = EvaluationRunSerializer
class EvaluationRunExecuteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        evaluation_run = get_object_or_404(
            EvaluationRun,
            pk=pk,
        )

        if evaluation_run.status == "running":
            return Response(
                {"detail": "Evaluation is already running."},
                status=status.HTTP_409_CONFLICT,
            )

        if evaluation_run.status == "completed":
            return Response(
                {"detail": "Evaluation has already completed."},
                status=status.HTTP_409_CONFLICT,
            )

        try:
            evaluation_run = run_evaluation(evaluation_run)

            return Response(
                EvaluationRunSerializer(evaluation_run).data,
                status=status.HTTP_200_OK,
            )

        except Exception as error:
            evaluation_run.refresh_from_db()

            return Response(
                {
                    "detail": "Evaluation execution failed.",
                    "error": str(error),
                    "run": EvaluationRunSerializer(evaluation_run).data,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

class EvaluationComparisonView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        run_ids = request.data.get("run_ids")

        if not isinstance(run_ids, list):
            return Response(
                {"detail": "run_ids must be a list."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            comparison_data = compare_evaluation_runs(run_ids)
            analysis = analyze_metric_comparison(comparison_data)

            return Response(
                {
                    "runs": comparison_data,
                    "analysis": analysis,
                },
                status=status.HTTP_200_OK,
            )

        except ValueError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )


class AIInsightsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        run_ids = request.data.get("run_ids")

        if not isinstance(run_ids, list) or not run_ids:
            return Response(
                {"detail": "run_ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            run_ids = [int(run_id) for run_id in run_ids]

            if any(run_id <= 0 for run_id in run_ids):
                raise ValueError

            result = run_ai_insights(run_ids)

            return Response(
                result,
                status=status.HTTP_200_OK,
            )

        except ValueError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as error:
            return Response(
                {
                    "detail": "AI Insights generation failed.",
                    "error": str(error),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class TestLabView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        question = request.data.get("question", "").strip()
        evaluation_case_id = request.data.get(
            "evaluation_case_id"
        )
        top_k = request.data.get("top_k", 5)

        evaluation_case = None
        expected_answer = ""

        # Validate dataset evaluation case if supplied
        if evaluation_case_id is not None:
            try:
                evaluation_case = EvaluationCase.objects.get(
                    pk=evaluation_case_id
                )
            except (EvaluationCase.DoesNotExist, ValueError):
                return Response(
                    {"detail": "Evaluation case not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            question = evaluation_case.question
            expected_answer = evaluation_case.expected_answer

        if not question:
            return Response(
                {"detail": "Question is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            top_k = int(top_k)

            if top_k < 1 or top_k > 50:
                raise ValueError

        except (TypeError, ValueError):
            return Response(
                {"detail": "top_k must be between 1 and 50."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            result = run_single_test(
                question=question,
                expected_answer=expected_answer,
                top_k=top_k,
                evaluation_case=evaluation_case,
            )

            result["evaluation_case_id"] = (
                evaluation_case.id
                if evaluation_case else None
            )

            return Response(
                result,
                status=status.HTTP_200_OK,
            )

        except Exception as error:
            return Response(
                {
                    "detail": "Test Lab execution failed.",
                    "error": str(error),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
