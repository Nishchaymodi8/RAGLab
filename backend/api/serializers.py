from django.contrib.auth.models import User
from rest_framework import serializers

from django.contrib.auth import authenticate
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from rag.models import Document, DocumentVersion,Chunk

from rag.models import (
    Dataset,
    EvaluationCase,
    RunConfiguration,
    EvaluationRun,
    QueryResult,
    MetricResult,
    RetrievedPassage,
    FailureDiagnosis,
)


class RegisterSerializer(serializers.ModelSerializer):
    confirm_password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["username", "email", "password", "confirm_password"]
        extra_kwargs = {
            "password": {"write_only": True},
        }

    def validate(self, data):
        if data["password"] != data["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."}
            )

        if User.objects.filter(email=data["email"]).exists():
            raise serializers.ValidationError(
                {"email": "A user with this email already exists."}
            )

        return data

    def create(self, validated_data):
        validated_data.pop("confirm_password")

        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
        )

        return user

class LoginSerializer(TokenObtainPairSerializer):

    def validate(self, attrs):
        data = super().validate(attrs)

        data["user"] = {
            "id": self.user.id,
            "username": self.user.username,
            "email": self.user.email,
        }

        return data



class DocumentSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    version = serializers.SerializerMethodField()
    chunks = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "source_name",
            "source_type",
            "source_uri",
            "status",
            "version",
            "chunks",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "status",
            "version",
            "chunks",
            "created_at",
        ]

    def get_status(self, obj):
        latest_version = obj.versions.order_by("-created_at").first()

        if not latest_version:
            return "pending"

        return latest_version.processing_status

    def get_version(self, obj):
        return obj.versions.count()

    def get_chunks(self, obj):
        latest_version = obj.versions.order_by("-created_at").first()

        if not latest_version:
            return 0

        return latest_version.chunks.count()
    status = serializers.SerializerMethodField()
    version = serializers.SerializerMethodField()
    chunks = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "source_name",
            "source_type",
            "source_uri",
            "status",
            "version",
            "chunks",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "version",
            "chunks",
            "created_at",
        ]

    def get_status(self, obj):
        latest_version = obj.versions.order_by("-created_at").first()

        if not latest_version:
            return "pending"

        return latest_version.processing_status

    def get_version(self, obj):
        return obj.versions.count()

    def get_chunks(self, obj):
        latest_version = obj.versions.order_by("-created_at").first()

        if not latest_version:
            return 0

        return latest_version.chunks.count()


class DatasetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dataset
        fields = [
            "id",
            "name",
            "description",
            "version",
            "content_hash",
            "created_at",
            "updated_at",
        ]


class EvaluationCaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = EvaluationCase
        fields = [
            "id",
            "dataset",
            "question",
            "expected_answer",
            "category",
            "difficulty",
            "answer_expected",
            "created_at",
        ]


class RunConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RunConfiguration
        fields = [
            "id",
            "strategy",
            "chunk_size",
            "chunk_overlap",
            "top_k",
            "embedding_model",
            "embedding_model_version",
            "retrieval_params",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class MetricResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = MetricResult
        fields = [
            "id",
            "metric_name",
            "k",
            "value",
        ]


class FailureDiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = FailureDiagnosis
        fields = [
            "failure_type",
            "severity",
            "reason",
            "created_at",
        ]


class RetrievedPassageSerializer(serializers.ModelSerializer):
    class Meta:
        model = RetrievedPassage
        fields = [
            "id",
            "chunk",
            "rank",
            "score",
            "relevance_label",
        ]


class QueryResultSerializer(serializers.ModelSerializer):
    retrieved_passages = RetrievedPassageSerializer(
        many=True,
        read_only=True,
    )
    failure_diagnosis = FailureDiagnosisSerializer(
        read_only=True,
    )

    class Meta:
        model = QueryResult
        fields = [
            "id",
            "evaluation_case",
            "retrieval_latency_ms",
            "generated_answer",
            "retrieved_count",
            "error",
            "retrieved_passages",
            "failure_diagnosis",
            "created_at",
        ]



class DocumentSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    version = serializers.SerializerMethodField()
    chunks = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "source_name",
            "source_type",
            "source_uri",
            "status",
            "version",
            "chunks",
            "created_at",
        ]

        read_only_fields = fields

    def get_latest_version(self, obj):
        return obj.versions.order_by("-created_at").first()

    def get_status(self, obj):
        latest_version = self.get_latest_version(obj)
        return latest_version.processing_status if latest_version else "pending"

    def get_version(self, obj):
        return obj.versions.count()

    def get_chunks(self, obj):
        latest_version = self.get_latest_version(obj)
        return latest_version.chunks.count() if latest_version else 0


class DocumentVersionSerializer(serializers.ModelSerializer):
    chunk_count = serializers.SerializerMethodField()

    class Meta:
        model = DocumentVersion
        fields = [
            "id",
            "content_hash",
            "processing_status",
            "chunk_count",
            "created_at",
        ]

    def get_chunk_count(self, obj):
        return obj.chunks.count()


class ChunkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chunk
        fields = [
            "id",
            "chunk_index",
            "text",
            "start_offset",
            "end_offset",
            "chunking_config",
            "created_at",
        ]

class EvaluationRunSerializer(serializers.ModelSerializer):
    configuration = RunConfigurationSerializer(read_only=True)
    configuration_id = serializers.PrimaryKeyRelatedField(
        queryset=RunConfiguration.objects.all(),
        source="configuration",
        write_only=True,
    )

    query_results = QueryResultSerializer(
        many=True,
        read_only=True,
    )

    metrics = serializers.SerializerMethodField()

    class Meta:
        model = EvaluationRun
        fields = [
            "id",
            "dataset",
            "configuration",
            "configuration_id",
            "status",
            "started_at",
            "completed_at",
            "created_at",
            "metrics",
            "query_results",
        ]
        read_only_fields = [
            "id",
            "status",
            "started_at",
            "completed_at",
            "created_at",
            "metrics",
            "query_results",
        ]

    def get_metrics(self, obj):
        return MetricResultSerializer(
            obj.metric_results.all(),
            many=True,
        ).data
