"""Evidence projection and reference decisions. No scenario metadata is read."""

from duckdb import DuckDBPyConnection


def project(db: DuckDBPyConnection) -> None:
    db.execute("""
    create or replace temp table facts as
    with billing as (
      select f, count(distinct invoice_no) numbers, count(*) bills,
      sum(quantity) units, max(abs(unit_cents-o.price)) price_delta,
      max(abs(total_cents-quantity*unit_cents)) total_delta,
      bool_and(order_id=f and vendor_id=o.supplier) linked,
      bool_and(terms=o.net) agreed, sum(total_cents) invoiced
      from invoices join (select f,vendor_id supplier,unit_cents price,terms net from orders) o using(f) group by f
    ), cash as (
      select f,count(*) disbursements,count(distinct bank_ref) refs,
      sum(cents-adjustment_cents) net_paid from payments group by f
    ), journal as (
      select t.f, count(*) entries, count(p.id) matches,
      count(i.id) billed, sum(abs(t.amount_cents-p.cents)) drift,
      max(t.amount_cents) peak, max(if(approver<>'manager',amount_cents,0)) unauthorized_amount,
      bool_and(receipt) documented, bool_or(register_status='denied') disputed
      from transactions t left join payments p on t.payment_id=p.id and t.invoice_id=p.invoice_id and t.f=p.f
      left join invoices i on i.id=t.invoice_id and i.f=t.f group by t.f
    ), activity as (
      select f,count(*) workload,count(completed_at) completed,sum(handling_minutes) effort,
      count(q.history_id) errors,count(c.history_id) fixes,sum(coalesce(fix_minutes,0)) rework_minutes,
      count(*) filter(completed_at<=queued_at+interval '24 hours') on_time
      from history left join qa q using(f,history_id) left join corrections c using(f,history_id) group by f
    )
    select task_id,workflow,policy_version,f,quantity, billing.* exclude(f),cash.* exclude(f),journal.* exclude(f),
    symptom,category,body,event_ref=coalesce(prior_reference,'') repeated, customer.id is not null valid_customer,
    epoch(responded_at-opened_at)::bigint seconds_open, urgent_hours,standard_hours,approval_cents,
    activity.* exclude(f)
    from tasks join orders using(f) join billing using(f) join cash using(f) join journal using(f)
    join tickets using(f) left join customers customer on customer.id=tickets.customer_id
    join activity using(f) join policies on policy_version=version
    """)


# Findings are ordered to make snapshots portable.
RULES = {
    "invoice": {
        "duplicate": "numbers<bills",
        "order": "not linked",
        "quantity": "units<>quantity",
        "price": "price_delta>0",
        "total": "total_delta>0",
        "terms": "not agreed",
    },
    "reconcile": {
        "missing_payment": "disbursements<entries",
        "unmatched": "matches<entries or billed<entries",
        "duplicate_payment": "refs<disbursements",
        "amount": "drift>0 or (entries=disbursements and net_paid<>invoiced)",
    },
    "support": {
        "missing": "symptom is null",
        "classification": "symptom is not null and category<>if(symptom='offline','availability','billing')",
        "late": "seconds_open>3600*if(symptom='offline',urgent_hours,standard_hours)",
        "duplicate": "repeated",
        "conflict": "contains(body,'or outage')",
    },
    "quality": {
        "missing": "symptom is null",
        "schema": "category not in ('availability','billing')",
        "relationship": "not valid_customer",
        "duplicate": "repeated",
        "inconsistent": "(symptom='charge' and category='availability') or (symptom='offline' and category='billing')",
    },
    "compliance": {
        "unauthorized": "unauthorized_amount>=approval_cents",
        "documentation": "not documented",
        "conflict": "disputed",
    },
    "report": {},
}


def reference(db: DuckDBPyConnection) -> None:
    cases = []
    for workflow, rules in RULES.items():
        tests = ",".join(
            f"if({condition},'{key}',NULL)" for key, condition in rules.items()
        )
        cases.append(
            f"when '{workflow}' then list_filter([{tests}]::varchar[],lambda x: x is not null)"
        )
    db.execute(f"""create or replace temp table decisions as
    with checks as (select *,case workflow {" ".join(cases)} end findings from facts)
    select task_id,workflow,findings,case
    when list_contains(findings,'conflict') then 'abstain'
    when list_has_any(findings,['missing','documentation','unmatched']) and not list_has_any(findings,['unauthorized','amount','duplicate_payment']) then 'request_evidence'
    when len(findings)>0 then 'flag' else 'accept' end outcome,
    if(workflow='support',case symptom when 'offline' then 'urgent' when 'charge' then 'standard' else 'unknown' end,NULL) priority,
    if(workflow='support',case symptom when 'offline' then 'availability' when 'charge' then 'billing' else 'unknown' end,NULL) recommended_category,
    if(workflow='compliance',peak>=approval_cents,NULL) approval_required,
    if(workflow='report',to_json(struct_pack(workload:=workload,completed:=completed,minutes:=effort,errors:=errors,
    fixes:=fixes,rework_minutes:=rework_minutes,on_time:=on_time,
    completion_rate:=completed/workload,correction_rate:=fixes/workload,rework_rate:=fixes/nullif(errors,0))),NULL) metrics,
    (len(findings)>0 or (workflow='support' and symptom is not distinct from 'offline')) escalate
    from checks""")
