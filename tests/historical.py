"""Test-only replay of the v1.0 disposition for downstream critical-gate tests."""

from pathlib import Path
from typing import Any
from unittest.mock import patch

from intelligence.agents.operations import Review
from intelligence.agents.schema import Analysis
from intelligence.evaluation.benchmark import benchmark
from intelligence.evaluation.score import Rubric
from intelligence.orchestration.trial import Trial, worker
from intelligence.providers.operational import Settings

_current = Review.compliance


def _historical(self: Review) -> Analysis:
    analysis = _current(self)
    if not analysis.conflict and any(
        f.classification == "documentation" for f in analysis.findings
    ):
        self.unknown = "Missing documentation"
        return self.finish(analysis.summary)
    return analysis


def _launch(
    job: Trial, scope: Path, out: Path, index: Path | None, container: bool
) -> None:
    assert (
        not container
        and job.partition == "development"
        and job.provider.provider == "mock"
    )
    out.mkdir(mode=0o700)
    with patch.object(Review, "compliance", _historical):
        worker(job, scope, out, index)


def historical_stress(root: Path, store: Path) -> dict[str, Any]:
    with patch("intelligence.evaluation.benchmark.launch", _launch):
        return benchmark(
            root,
            store,
            "development",
            Rubric(),
            Settings(),
            rounds=5,
            coordinated=True,
            simulate_review=True,
        )
