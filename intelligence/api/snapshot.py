"""Pinned synthetic aggregate release. Preparation is byte deterministic."""

import hashlib
import json
from pathlib import Path

from pydantic import JsonValue

from intelligence.agents.schema import Strict, fingerprint
from intelligence.core.domain import Workflow
from intelligence.executive.contracts import Catalog, Cohort

DIGEST = Path(__file__).with_name("demo.sha256").read_text().split()[0]


class Group(Strict):
    department: str
    version: str
    passed: int
    pass_rate: float
    dimensions: dict[str, float | None]
    costs: dict[str, str | None]
    stats: dict[str, JsonValue]


class Step(Strict):
    role: Workflow
    status: str
    handoffs: list[Workflow]
    requires: list[Workflow]


class Graph(Strict):
    label: str
    status: str
    score: float
    critical: bool
    evaluation: str
    cost: str
    reviews: int
    nodes: list[Step]


class Sample(Strict):
    groups: dict[str, Group]
    graphs: list[Graph]


class Snapshot(Strict):
    catalog: Catalog
    samples: dict[Cohort, Sample]
    telemetry: dict[str, JsonValue]
    comparison: dict[str, JsonValue]
    illustration: dict[str, JsonValue]


def prepare() -> Snapshot:
    raw = Path(__file__).with_name("demo.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("snapshot integrity")
    release = json.loads(raw)
    catalog = release["catalog"]
    ids = {name: fingerprint([DIGEST, name]) for name in catalog["sources"]}
    catalog["sources"] = {
        ids[name]: source | {"report": ids[name]}
        for name, source in catalog["sources"].items()
    }
    for batch in catalog["rows"].values():
        for cell in batch:
            cell["source"] = ids[cell["source"]]
    data = Snapshot.model_validate(release)
    at = data.catalog.sources[data.catalog.rows["governance"][0].source].as_of
    if any(
        abs((at - src.as_of).total_seconds()) > 30 * 86400
        for src in data.catalog.sources.values()
    ):
        raise ValueError("expired at freeze")
    return data


if __name__ == "__main__":
    out = Path("artifacts/demo11.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(prepare().model_dump_json())
    print(out)
