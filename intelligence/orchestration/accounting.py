from datetime import UTC, datetime

from intelligence.agents.schema import Run

from .contracts import Allocation, Consumption, Failure, Frame, Receipt, Request


def allowance(req: Request) -> int:
    # Fixed schema, closed fields and syn-1 bundle cardinalities. Live usage is estimated.
    return 1024 if req.provider.provider == "mock" else 8192


def price(req: Request) -> int | None:
    p = req.provider
    if p.provider == "mock":
        return 0
    if p.input_rate is None or p.output_rate is None:
        return None
    return max(p.input_rate, p.output_rate)


def room(s: Frame, *, planner: bool = False) -> str | None:
    b = s.request.budget
    c = s.consumed
    if (datetime.now(UTC) - s.identity.started).total_seconds() >= b.seconds:
        return "duration"
    if not planner and c.executions + len(s.reserved) >= b.executions:
        return "executions"
    if c.requests + sum(a.requests for a in s.reserved) >= min(
        b.requests, s.request.provider.requests
    ):
        return "requests"
    if c.tokens + sum(a.tokens for a in s.reserved) + allowance(s.request) > b.tokens:
        return "tokens"
    rate = price(s.request)
    if b.micro_usd is not None:
        if rate is None or c.micro_usd is None:
            return "unknown_cost"
        if (
            c.micro_usd
            + sum(a.micro_usd or 0 for a in s.reserved)
            + allowance(s.request) * rate
            > b.micro_usd
        ):
            return "cost"
    return None


def reserve(s: Frame, task_index: int) -> Allocation:
    assert s.plan
    b = s.request.budget
    rate = price(s.request)
    amount = allowance(s.request)
    retries = min(
        s.request.provider.retries,
        b.retries - s.consumed.retries - sum(a.retries for a in s.reserved),
    )
    for retry in range(retries, -1, -1):
        tokens = amount * (1 + retry)
        item = Allocation(
            task=s.plan.assignments[task_index].task,
            retries=retry,
            requests=retry + 1,
            tokens=tokens,
            micro_usd=None if rate is None else tokens * rate,
        )
        if not retry:
            return item
        # Test available capacity including prior parallel reservations.
        previous = item.model_copy(
            update={
                "tokens": retry * amount,
                "requests": retry,
                "micro_usd": None if rate is None else retry * amount * rate,
            }
        )
        if not room(s.model_copy(update={"reserved": (*s.reserved, previous)})):
            return item
    raise ValueError("invalid retry capacity")


def receipt(run: Run) -> Receipt:
    e = run.execution
    return Receipt(
        run_id=e.run_id,
        model=e.model,
        mode=run.mode,
        attempts=run.attempts,
        usage=e.usage,
        failure=Failure(
            task=e.task.task_id, category=e.error.category, retryable=e.error.retryable
        )
        if e.error
        else None,
    )


def charge(c: Consumption, r: Receipt, planner: bool = False) -> Consumption:
    return Consumption(
        steps=c.steps,
        executions=c.executions + int(not planner),
        requests=c.requests + r.attempts,
        retries=c.retries + max(0, r.attempts - 1),
        tokens=c.tokens + r.usage.input_tokens + r.usage.output_tokens,
        micro_usd=None
        if c.micro_usd is None
        else c.micro_usd + r.usage.estimated_micro_usd,
    )


def overrun(s: Frame) -> str | None:
    b = s.request.budget
    c = s.consumed
    if c.tokens > b.tokens:
        return "tokens"
    if b.micro_usd is not None:
        if c.micro_usd is None:
            return "unknown_cost"
        if c.micro_usd > b.micro_usd:
            return "cost"
    if (datetime.now(UTC) - s.identity.started).total_seconds() > b.seconds:
        return "duration"
    return None
