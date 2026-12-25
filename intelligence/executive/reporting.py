"""Only validated facts are rendered. Free-form prompts never enter the report."""

from collections import defaultdict
from decimal import Decimal

from .contracts import Answer, Cell, Tool


def display(c: Cell) -> str:
    if c.value is None:
        if c.metric == "payback":
            return "not reached"
        return "unavailable"
    if isinstance(c.value, bool):
        return "yes" if c.value else "no"
    if c.unit == "status" or c.unit == "factor":
        return str(c.value).replace("_", " ")
    val = Decimal(str(c.value))
    if c.unit == "ratio":
        return f"{val * 100:,.2f}%"
    if c.unit == "USD":
        return f"${val:,.2f}"
    if c.unit in (
        "ms",
        "milliseconds",
        "points",
        "hours",
        "score points",
        "executions/hour",
    ):
        return f"{val:,.2f} {c.unit}"
    return f"{val} {c.unit}"


def markdown(a: Answer) -> str:
    lookup = {c.ref: c for c in a.claims}
    lines = [
        f"# Executive intelligence — {a.plan.briefing or a.plan.intent}",
        f"**{a.status.capitalize()}** · {a.usage.mode} · {a.usage.model}",
        "## 1. Executive summary",
    ]
    if a.recommendations:
        first = a.recommendations[0]
        lines.append(
            f"**{first.subject.title()}** — {first.action} [{', '.join(first.evidence)}]"
        )
    for ref in a.highlights:
        c = lookup[ref]
        lines.append(
            f"- {a.sources[c.source].configuration} · {c.subject.title()} · {c.metric.replace('_', ' ')} **{display(c)}** [{ref}]"
        )
    if a.interpretation:
        lines.append("Advisory interpretation · " + a.interpretation.replace("_", " "))
    lines.extend(a.limitations)
    panels: tuple[tuple[str, tuple[Tool, ...]], ...] = (
        ("Operational performance", ("operations",)),
        ("Independent evaluation", ("evaluation",)),
        ("Financial and productivity intelligence", ("finance", "forecast")),
        ("Governance and risk", ("governance",)),
        ("Changes and emerging concerns", ("monitor", "comparison")),
    )
    for i, (name, tools) in enumerate(panels, 2):
        if not a.plan.briefing and not any(c.tool in tools for c in a.claims):
            continue
        lines.append(f"## {i}. {name}")
        for tool in tools:
            groups: dict[str, list[Cell]] = defaultdict(list)
            for c in a.claims:
                if c.tool == tool:
                    groups[c.source].append(c)
            for source, cells in groups.items():
                s = a.sources[source]
                lines.append(
                    f"**{cells[0].kind.title()}** · {s.configuration} · {s.period} · [{source[:12]}]"
                )
                lines.extend(
                    [
                        "| Subject | Metric | Result | n | Evidence |",
                        "|---|---|---:|---:|---|",
                    ]
                )
                for c in cells:
                    lines.append(
                        f"| {c.subject} | {c.metric.replace('_', ' ')} | {display(c)} | {c.n if c.n is not None else '—'} | {c.ref} |"
                    )
        if not any(c.tool in tools for c in a.claims):
            lines.append("Outside this request or unavailable.")
    lines.append("## 7. Priority recommendations")
    for item in a.recommendations:
        lines.append(
            f"- **{item.priority.upper()} · {item.subject}** — {item.action} {item.owner}. Risk — {item.risk}. {item.limitation} [{', '.join(item.evidence)}]"
        )
    lines.append("## 8. Methodology and evidence")
    lines.append(
        "Task, workflow and independent-group counts are separate. Values are rounded for display. Recommendations are advisory."
    )
    for k, v in a.sources.items():
        lines.append(
            f"- [{k[:12]}] `{k}` · {v.version} · {v.configuration} · as of {v.as_of.isoformat()} · {', '.join(map(str, v.benchmarks)) or 'registry or scenario'} · {v.assumptions} {v.limitation}"
        )
    return "\n\n".join(lines).replace("|\n\n|", "|\n|") + "\n"
