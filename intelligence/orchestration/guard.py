"""An adapter per allocation. No shared counters, connections or raw handoff text."""

import json
from datetime import UTC, datetime

from intelligence.providers.base import Request, Response
from intelligence.providers.operational import Adapter, failure

from .contracts import Assignment, Frame
from .journal import Journal


class Guard(Adapter):
    def __init__(self, inner: Adapter, s: Frame, a: Assignment, store: Journal):
        super().__init__(inner.settings, fixture=inner.fixture)
        self.inner = inner
        self.store = store
        self.deadline = s.identity.started.timestamp() + s.request.budget.seconds
        self.references = {
            e.uri[3:]
            for h in s.handoffs
            if h.target_task == a.task
            for e in h.evidence
            if e.uri.startswith("kb/")
        }
        self.context = [
            {"reason": h.reason, "issues": list(h.findings), "origin": h.origin}
            for h in s.handoffs
            if h.target_task == a.task
        ]

    def generate(self, request: Request) -> Response:
        if self.store.cancelled or datetime.now(UTC).timestamp() >= self.deadline:
            raise failure("invalid_request")
        self.remaining -= 1
        if self.context:
            prompt = json.loads(request.prompt)
            prompt["same_case_review"] = self.context
            if "passages" in prompt:
                prompt["shared_references"] = sorted(
                    self.references.intersection(prompt["passages"])
                )
            request = request.model_copy(
                update={"prompt": json.dumps(prompt, sort_keys=True)}
            )
        return self.inner.generate(request)
