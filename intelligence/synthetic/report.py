"""Aggregate-only Markdown report. Never include raw ticket bodies."""

import json
from pathlib import Path

from .storage import FLAGS, restricted


def report(root: Path) -> str:
    manifest = json.loads((root / "manifest.json").read_text())
    config = manifest["config"]
    lines = [
        "# Synthetic enterprise analysis",
        f"Dataset {manifest['version']} · {config['profile']} · seed {config['seed']} · {config['months']} months",
        "Simulated observations only. All monetary amounts are USD cents. No AI performance is measured.",
        "## Artifact inventory",
        "|Artifact|Rows|",
        "|---|---:|",
    ]
    for name, entry in sorted(manifest["files"].items()):
        lines.append(f"|{name}|{entry['rows']:,}|")
    with restricted(root) as db:

        def table(title: str, sql: str, *, chart: bool = False) -> None:
            cursor = db.execute(sql)
            headers = [field[0].replace("_", " ") for field in cursor.description]
            rows = cursor.fetchall()
            if chart:
                headers.append("Relative volume")
                maximum = max((row[1] for row in rows), default=1) or 1
            lines.extend(
                [
                    "",
                    "## " + title,
                    "",
                    "|" + "|".join(headers) + "|",
                    "|" + "|".join(["---"] * len(headers)) + "|",
                ]
            )
            for row in rows:
                cells = ["—" if v is None else str(v) for v in row]
                if chart:
                    cells.append("█" * round(24 * row[1] / maximum))
                lines.append("|" + "|".join(cells) + "|")

        table(
            "Employee distribution",
            "select name,count(*) staff,round(avg(experience),2) mean_years from employees join departments d on dept=d.id group by 1 order by 1",
        )
        table(
            "Customer distribution",
            "select tier,count(*) customers from customers group by 1 order by 1",
        )
        table(
            "Tasks and policy outcomes",
            """select workflow,count(*) tasks,count(*) filter(outcome<>'accept') exceptions,
            count(*) filter(outcome='abstain') abstentions,count(*) filter(outcome='request_evidence') requests,
            sum(escalate) escalations from truth group by 1 order by 1""",
            chart=True,
        )
        table(
            "Manual baseline by complexity",
            """select complexity,count(*) runs,round(avg(handling_minutes),2) mean_min,
            median(handling_minutes) median_min,quantile_disc(handling_minutes,0.95) p95_min,
            round(100*avg((completed_at-queued_at<=interval '24 hours')::int),2) sla_pct,
            round(100*count(q.history_id)/count(*),2) error_pct,count(c.history_id) corrections,
            median(fix_minutes) median_fix_min,quantile_disc(fix_minutes,0.95) p95_fix_min,
            sum(h.labor_cents) labor,sum(c.labor_cents) rework_labor,sum(exposure_cents) simulated_exposure
            from history h left join qa q using(f,history_id) left join corrections c using(f,history_id) group by 1 order by 1""",
        )
        table(
            "Benchmark coverage",
            """select partition_name,count(*) tasks,count(distinct f) families,min(requested_at) first_request,max(requested_at) last_request,
            count(*) filter(severity='high') high,count(*) filter(outcome<>'accept') exceptions
            from splits join tasks using(task_id,f) join truth using(task_id) group by 1 order by 4""",
        )
        table(
            "Adjudicated severity",
            "select severity,count(*) tasks from truth group by 1 order by 1",
        )
        table(
            "Missing evidence",
            """select count(*) tickets,count(*)-count(symptom) missing_symptoms,
            (select count(*) from transactions where not receipt) postings_without_receipt,
            (select count(*) from transactions t anti join payments p on t.payment_id=p.id) unlinked_payments from tickets""",
        )
        table(
            "Injection prevalence per order family (flags can overlap)",
            """with flags as (unpivot ledger on """
            + ",".join(FLAGS)
            + """ into name scenario value active)
            select scenario,sum(active) families,round(100*sum(active)/(select count(*) from orders),3) pct
            from flags group by 1 order by 2 desc,1""",
            chart=True,
        )
        table(
            "Co-occurrence across all families",
            """with all_events as (select coalesce(bad_total,false)::int a,
            coalesce(late,false)::int b,coalesce(undocumented,false)::int c from orders left join ledger using(f))
            select count(*) families,(select count(*) from ledger) injected,
            round(100*(select count(*) from ledger)/count(*),2) injected_pct,sum(a*b) total_and_late,
            round(corr(a,b),3) phi_total_late,round(corr(a,c),3) phi_total_no_receipt from all_events""",
        )
        table(
            "Quarterly activity by posting and request dates",
            """with volume as (select date_trunc('quarter',posted_at) period_start,
            count(*) postings,sum(amount_cents) posted_cents from transactions group by 1),
            workload as (select date_trunc('quarter',requested_at) period_start,count(*) tasks from tasks group by 1)
            select period_start,coalesce(postings,0) postings,posted_cents,tasks from volume full join workload using(period_start) order by 1""",
            chart=True,
        )
    return "\n".join(lines) + "\n"
