"""Offline evaluation harness and typed dataset inputs."""

from importlib.util import find_spec

# Python imports this package before executing a benchmark with python -m.
if find_spec("app") is None:
    from scripts.retrieval_env import bootstrap

    bootstrap()

from ai_pipeline.evaluation.dataset import EvaluationDataset, EvaluationDocument, load_dataset
from ai_pipeline.evaluation.runner import RetrievalRunInput, run_paired_m8

__all__ = [
    "EvaluationDataset",
    "EvaluationDocument",
    "RetrievalRunInput",
    "load_dataset",
    "run_paired_m8",
]
