import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections

from api.services.evaluation_runner_service import run_evaluation
from rag.models import EvaluationRun


logger = logging.getLogger(__name__)
executor = ThreadPoolExecutor(max_workers=1)


def _execute_evaluation(evaluation_run_id):
    close_old_connections()

    try:
        evaluation_run = EvaluationRun.objects.select_related(
            "dataset",
            "configuration",
        ).get(pk=evaluation_run_id)
        return run_evaluation(evaluation_run)
    except Exception:
        logger.exception(
            "Evaluation run %s failed during background execution.",
            evaluation_run_id,
        )
        raise
    finally:
        close_old_connections()


def start_evaluation_run(evaluation_run_id):
    return executor.submit(
        _execute_evaluation,
        evaluation_run_id,
    )
