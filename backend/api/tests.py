from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from api.services.experiment_comparison_service import (
    analyze_metric_comparison,
    compare_evaluation_runs,
)
from api.services.evaluation_execution_service import (
    start_evaluation_run,
)
from rag.models import (
    Dataset,
    EvaluationCase,
    EvaluationRun,
    MetricResult,
    QueryResult,
    RunConfiguration,
)


class HealthCheckTests(TestCase):
    def test_health_check(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["service"], "raglab-api")


class ExperimentComparisonTestData:
    def setUp(self):
        super().setUp()
        self.dataset = Dataset.objects.create(
            name="Comparison Dataset",
            version="1.0",
        )
        self.case = EvaluationCase.objects.create(
            dataset=self.dataset,
            question="What is RAG?",
        )

    def create_run(self, strategy, status="completed", cases=None):
        configuration = RunConfiguration.objects.create(
            strategy=strategy,
            top_k=5,
        )
        run = EvaluationRun.objects.create(
            dataset=self.dataset,
            configuration=configuration,
            status=status,
        )

        for evaluation_case in cases if cases is not None else [self.case]:
            QueryResult.objects.create(
                evaluation_run=run,
                evaluation_case=evaluation_case,
            )

        return run


class ExperimentComparisonServiceTests(
    ExperimentComparisonTestData,
    TestCase,
):
    def test_compare_runs_preserves_order_and_analyzes_metric_winner(self):
        first_run = self.create_run("semantic")
        second_run = self.create_run("hybrid")
        MetricResult.objects.create(
            evaluation_run=first_run,
            metric_name="recall_at_k",
            k=5,
            value=0.4,
        )
        MetricResult.objects.create(
            evaluation_run=second_run,
            metric_name="recall_at_k",
            k=5,
            value=0.8,
        )

        runs = compare_evaluation_runs(
            [second_run.id, first_run.id]
        )
        analysis = analyze_metric_comparison(runs)

        self.assertEqual(
            [run["run_id"] for run in runs],
            [second_run.id, first_run.id],
        )
        self.assertEqual(analysis[0]["winner"], second_run.id)
        self.assertAlmostEqual(analysis[0]["difference"], -0.4)

    def test_compare_runs_requires_two_runs(self):
        run = self.create_run("semantic")

        with self.assertRaisesMessage(
            ValueError,
            "At least two evaluation runs are required.",
        ):
            compare_evaluation_runs([run.id])

    def test_compare_runs_rejects_unknown_run(self):
        run = self.create_run("semantic")

        with self.assertRaisesMessage(
            ValueError,
            "One or more evaluation runs were not found.",
        ):
            compare_evaluation_runs([run.id, run.id + 100])

    def test_compare_runs_rejects_incomplete_run(self):
        completed_run = self.create_run("semantic")
        pending_run = self.create_run("hybrid", status="pending")

        with self.assertRaisesMessage(
            ValueError,
            f"Evaluation run {pending_run.id} is not completed.",
        ):
            compare_evaluation_runs(
                [completed_run.id, pending_run.id]
            )

    def test_compare_runs_rejects_different_datasets(self):
        first_run = self.create_run("semantic")
        other_dataset = Dataset.objects.create(
            name="Other Dataset",
            version="1.0",
        )
        other_configuration = RunConfiguration.objects.create(
            strategy="hybrid",
        )
        second_run = EvaluationRun.objects.create(
            dataset=other_dataset,
            configuration=other_configuration,
            status="completed",
        )

        with self.assertRaisesMessage(
            ValueError,
            "Evaluation runs must belong to the same dataset.",
        ):
            compare_evaluation_runs([first_run.id, second_run.id])

    def test_compare_runs_rejects_different_evaluation_cases(self):
        first_run = self.create_run("semantic")
        second_case = EvaluationCase.objects.create(
            dataset=self.dataset,
            question="What does retrieval mean?",
        )
        second_run = self.create_run(
            "hybrid",
            cases=[second_case],
        )

        with self.assertRaisesMessage(
            ValueError,
            "Evaluation runs must contain the same evaluation cases.",
        ):
            compare_evaluation_runs([first_run.id, second_run.id])

    def test_analysis_reports_ties_and_incomplete_metrics(self):
        tied = analyze_metric_comparison([
            {
                "run_id": 1,
                "metrics": [{
                    "metric_name": "recall_at_k",
                    "k": 5,
                    "value": 0.5,
                }],
            },
            {
                "run_id": 2,
                "metrics": [{
                    "metric_name": "recall_at_k",
                    "k": 5,
                    "value": 0.5,
                }],
            },
        ])
        incomplete = analyze_metric_comparison([
            {
                "run_id": 1,
                "metrics": [{
                    "metric_name": "recall_at_k",
                    "k": 5,
                    "value": 0.5,
                }],
            },
            {
                "run_id": 2,
                "metrics": [],
            },
        ])

        self.assertEqual(tied[0]["winner"], "tie")
        self.assertFalse(incomplete[0]["comparison_complete"])
        self.assertIsNone(incomplete[0]["winner"])


class EvaluationRunComparisonAPITests(
    ExperimentComparisonTestData,
    APITestCase,
):
    def setUp(self):
        super().setUp()
        user = get_user_model().objects.create_user(
            username="comparison-tester"
        )
        self.client.force_authenticate(user=user)

    def test_compare_runs_returns_run_data_and_metric_analysis(self):
        first_run = self.create_run("semantic")
        second_run = self.create_run("hybrid")
        MetricResult.objects.create(
            evaluation_run=first_run,
            metric_name="recall_at_k",
            k=5,
            value=0.4,
        )
        MetricResult.objects.create(
            evaluation_run=second_run,
            metric_name="recall_at_k",
            k=5,
            value=0.8,
        )

        response = self.client.post(
            reverse("evaluation-run-comparison"),
            {"run_ids": [first_run.id, second_run.id]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["runs"]), 2)
        self.assertEqual(
            response.data["analysis"][0]["winner"],
            second_run.id,
        )

    def test_compare_runs_rejects_invalid_request(self):
        response = self.client.post(
            reverse("evaluation-run-comparison"),
            {"run_ids": [1]},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_compare_runs_returns_bad_request_for_unknown_run(self):
        response = self.client.post(
            reverse("evaluation-run-comparison"),
            {"run_ids": [1001, 1002]},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            response.data["detail"],
            "One or more evaluation runs were not found.",
        )

    def test_compare_runs_requires_authentication(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            reverse("evaluation-run-comparison"),
            {"run_ids": [1, 2]},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class EvaluationRunAPITests(
    ExperimentComparisonTestData,
    APITestCase,
):
    def setUp(self):
        super().setUp()
        user = get_user_model().objects.create_user(
            username="evaluation-run-tester"
        )
        self.client.force_authenticate(user=user)

    def test_create_run_queues_evaluation_and_returns_accepted(self):
        request_data = {
            "dataset_id": self.dataset.id,
            "configuration": {
                "strategy": "hybrid",
                "chunk_size": 500,
                "chunk_overlap": 50,
                "top_k": 5,
                "retrieval_params": {
                    "rerank": False,
                    "lexical_engine": "bm25",
                },
            },
        }

        with patch("api.views.start_evaluation_run") as start_run:
            response = self.client.post(
                reverse("evaluation-run-list-create"),
                request_data,
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_202_ACCEPTED,
        )
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(
            response.data["configuration"]["strategy"],
            "hybrid",
        )
        start_run.assert_called_once_with(response.data["id"])
        self.assertTrue(
            EvaluationRun.objects.filter(
                id=response.data["id"],
                status="pending",
            ).exists()
        )

    def test_create_run_rejects_empty_dataset(self):
        empty_dataset = Dataset.objects.create(
            name="Empty Dataset",
            version="1.0",
        )

        response = self.client.post(
            reverse("evaluation-run-list-create"),
            {
                "dataset_id": empty_dataset.id,
                "configuration": {"strategy": "semantic"},
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertFalse(
            EvaluationRun.objects.filter(dataset=empty_dataset).exists()
        )

    def test_create_run_rejects_unsupported_strategy(self):
        response = self.client.post(
            reverse("evaluation-run-list-create"),
            {
                "dataset_id": self.dataset.id,
                "configuration": {"strategy": "unknown"},
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(EvaluationRun.objects.count(), 0)

    def test_list_and_detail_return_persisted_evaluation_data(self):
        run = self.create_run("semantic")
        MetricResult.objects.create(
            evaluation_run=run,
            metric_name="recall_at_k",
            k=5,
            value=0.75,
        )

        list_response = self.client.get(
            reverse("evaluation-run-list-create")
        )
        detail_response = self.client.get(
            reverse("evaluation-run-detail", args=[run.id])
        )

        self.assertEqual(
            list_response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(len(list_response.data), 1)
        self.assertEqual(
            list_response.data[0]["metric_results"][0]["value"],
            0.75,
        )
        self.assertEqual(
            detail_response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            detail_response.data["query_results"][0]["question"],
            self.case.question,
        )

    def test_run_endpoints_require_authentication(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(
            reverse("evaluation-run-list-create")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class EvaluationExecutionServiceTests(
    ExperimentComparisonTestData,
    TransactionTestCase,
):
    def test_background_worker_loads_and_executes_run(self):
        run = self.create_run("semantic", status="pending")

        def complete_run(evaluation_run):
            evaluation_run.status = "completed"
            evaluation_run.save(update_fields=["status"])
            return evaluation_run

        with patch(
            "api.services.evaluation_execution_service.run_evaluation",
            side_effect=complete_run,
        ) as execute_run:
            result = start_evaluation_run(run.id).result(timeout=10)

        run.refresh_from_db()
        self.assertEqual(result.id, run.id)
        self.assertEqual(run.status, "completed")
        execute_run.assert_called_once()

from unittest.mock import patch
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status

from rag.models import Dataset, RunConfiguration, EvaluationRun


class EvaluationRunInsightsTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="tester",
            email="tester@example.com",
            password="testpassword123",
        )
        self.client.force_authenticate(user=self.user)

        self.dataset = Dataset.objects.create(
            name="Insights Test Dataset",
            description="Test",
            version="1.0",
        )
        self.config = RunConfiguration.objects.create(
            strategy="hybrid",
            chunk_size=500,
            chunk_overlap=50,
            top_k=5,
            embedding_model="all-MiniLM-L6-v2",
        )

    def test_insights_rejects_incomplete_run(self):
        run = EvaluationRun.objects.create(
            dataset=self.dataset,
            configuration=self.config,
            status="running",
        )
        response = self.client.post(
            reverse("ai-insights"),
            {"run_ids": [run.id]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch(
        "api.views.run_ai_insights",
        return_value={
            "run_ids": [1],
            "insights": {"summary": "Mocked insight summary."},
        },
    )
    def test_insights_returns_summary_for_completed_run(self, mock_gen):
        run = EvaluationRun.objects.create(
            dataset=self.dataset,
            configuration=self.config,
            status="completed",
        )
        response = self.client.post(
            reverse("ai-insights"),
            {"run_ids": [run.id]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["insights"]["summary"],
            "Mocked insight summary.",
        )
        mock_gen.assert_called_once_with([run.id])