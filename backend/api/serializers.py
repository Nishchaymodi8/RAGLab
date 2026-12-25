from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers

from django.contrib.auth import authenticate
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from rag.models import Document, DocumentVersion,Chunk

from rag.models import (
    Dataset,
    EvaluationCase,
    EvaluationRun,
    FailureDiagnosis,
    MetricResult,
    QueryResult,
    RetrievedPassage,
    RunConfiguration,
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


class EvaluationRunComparisonRequestSerializer(serializers.Serializer):
    run_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        min_length=2,
    )

    def validate_run_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Run IDs must be unique."
            )

        return value


class RunConfigurationInputSerializer(serializers.ModelSerializer):
    strategy = serializers.ChoiceField(
        choices=["semantic", "lexical", "hybrid"]
    )
    top_k = serializers.IntegerField(
        min_value=1,
        max_value=50,
        required=False,
    )
    retrieval_params = serializers.DictField(
        child=serializers.JSONField(),
        required=False,
    )

    class Meta:
        model = RunConfiguration
        fields = [
            "strategy",
            "chunk_size",
            "chunk_overlap",
            "top_k",
            "embedding_model",
            "embedding_model_version",
            "retrieval_params",
        ]
        extra_kwargs = {
            "chunk_size": {"min_value": 1, "required": False},
            "chunk_overlap": {"min_value": 0, "required": False},
            "embedding_model": {"required": False},
            "embedding_model_version": {"required": False},
        }

    def validate_retrieval_params(self, value):
        lexical_engine = value.get("lexical_engine", "bm25")
        if lexical_engine not in {"bm25", "postgres_fts"}:
            raise serializers.ValidationError(
                "lexical_engine must be 'bm25' or 'postgres_fts'."
            )

        rerank = value.get("rerank", False)
        if not isinstance(rerank, bool):
            raise serializers.ValidationError(
                "rerank must be a boolean."
            )

        return value


class EvaluationRunCreateSerializer(serializers.Serializer):
    dataset_id = serializers.PrimaryKeyRelatedField(
        queryset=Dataset.objects.all(),
        source="dataset",
    )
    configuration = RunConfigurationInputSerializer()

    def validate_dataset_id(self, dataset):
        if not dataset.evaluation_cases.exists():
            raise serializers.ValidationError(
                "The dataset must contain at least one evaluation case."
            )

        return dataset

    @transaction.atomic
    def create(self, validated_data):
        configuration = RunConfiguration.objects.create(
            **validated_data.pop("configuration")
        )
        return EvaluationRun.objects.create(
            configuration=configuration,
            **validated_data,
        )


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
        ]


class MetricResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = MetricResult
        fields = ["metric_name", "k", "value"]


class FailureDiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = FailureDiagnosis
        fields = ["failure_type", "severity", "reason"]


class RetrievedPassageSerializer(serializers.ModelSerializer):
    chunk_text = serializers.CharField(
        source="chunk.text",
        read_only=True,
    )

    class Meta:
        model = RetrievedPassage
        fields = [
            "chunk",
            "chunk_text",
            "rank",
            "score",
            "relevance_label",
        ]


class QueryResultSerializer(serializers.ModelSerializer):
    question = serializers.CharField(
        source="evaluation_case.question",
        read_only=True,
    )
    retrieved_passages = RetrievedPassageSerializer(
        many=True,
        read_only=True,
    )
    failure_diagnosis = FailureDiagnosisSerializer(
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = QueryResult
        fields = [
            "id",
            "evaluation_case",
            "question",
            "retrieval_latency_ms",
            "generated_answer",
            "retrieved_count",
            "error",
            "retrieved_passages",
            "failure_diagnosis",
        ]


class EvaluationRunSummarySerializer(serializers.ModelSerializer):
    dataset = DatasetSerializer(read_only=True)
    configuration = RunConfigurationSerializer(read_only=True)
    metric_results = MetricResultSerializer(many=True, read_only=True)

    class Meta:
        model = EvaluationRun
        fields = [
            "id",
            "dataset",
            "configuration",
            "status",
            "started_at",
            "completed_at",
            "created_at",
            "metric_results",
        ]


class EvaluationRunDetailSerializer(EvaluationRunSummarySerializer):
    query_results = QueryResultSerializer(many=True, read_only=True)

    class Meta(EvaluationRunSummarySerializer.Meta):
        fields = EvaluationRunSummarySerializer.Meta.fields + [
            "query_results",
        ]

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