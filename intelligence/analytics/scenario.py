"""Independent illustrative data. No real execution dates or scorecards are altered."""

from datetime import UTC, datetime, timedelta
from random import Random

from .models import Observation


def scenario(seed: int = 42, *, inject: bool = True) -> list[Observation]:
    rng = Random(seed)
    rows = []
    for day in range(28):
        volume = 60 + (day % 3) * 12
        shifted = inject and day >= 14
        for i in range(volume):
            ident = f"illustration-{seed}-{day}-{i}"
            at = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(days=day, seconds=i)
            complex_case = i < round(volume * (0.65 if shifted else 0.2))
            error = i % 4 == 1 if shifted else i % 25 == 1
            latency = round(rng.gauss(110 + 10 * complex_case + 85 * shifted, 5), 2)
            if inject and day == 10 and i == 0:
                latency = 1500
            rows.append(
                Observation(
                    id=ident,
                    batch="illustrative",
                    task=ident,
                    cases=(ident,),
                    role="invoice",
                    department="Procurement",
                    complexity=2 if complex_case else 1,
                    risk="financial control",
                    model="scenario",
                    provider="fixture",
                    version="1",
                    configuration="illustrative",
                    instruction="fixture",
                    population="injected" if inject else "control",
                    rubric="illustrative",
                    partition="scenario",
                    mode="illustrative",
                    event=at,
                    processed=at + timedelta(minutes=15),
                    status="fail" if error else "pass",
                    scenario=True,
                    values={
                        "score": 50 if error else 98,
                        "latency": latency,
                        "accuracy": int(not error),
                        "critical": 0,
                        "completed": 1,
                        "failure": 0,
                        "compliance": int(not error),
                        "escalation": int(not error),
                        "abstention": int(error),
                        "evidence": int(not error),
                    },
                )
            )
    return rows
