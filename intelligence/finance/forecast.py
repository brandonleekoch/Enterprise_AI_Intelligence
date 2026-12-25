"""Period-end economic equivalents, never a prediction of payroll savings."""

import itertools
from datetime import date
from decimal import Decimal as D

from intelligence.analytics.models import Report

from .model import Scenario


def ratio(a: D, b: D) -> D | None:
    return a / b if b else None


def economics(benefit: D, operating: D, capital: D) -> Report:
    total = operating + capital
    return {
        "gross_benefit": benefit,
        "operating": operating,
        "investment": capital,
        "tco": total,
        "net": benefit - total,
        "operating_roi": ratio(benefit - operating, operating),
        "loaded_roi": ratio(benefit - total, total),
        "benefit_cost": ratio(benefit, total),
    }


def npv(flows: list[D], rate: D) -> D:
    if rate <= -1 or not flows:
        raise ValueError("invalid flows or discount")
    value = D(0)
    for flow in reversed(flows):
        value = value / (1 + rate) + flow
    return value


def irr(flows: list[D]) -> Report:
    signs = [v > 0 for v in flows if v]
    changes = sum(a != b for a, b in itertools.pairwise(signs))
    if changes != 1:
        return {"status": "multiple_possible" if changes else "undefined", "rate": None}
    low, high = D("-.999999999"), D(1)
    while (npv(flows, high) > 0) != signs[0] and high < 10**12:
        high *= 2
    if (npv(flows, low) > 0) == signs[0] or (npv(flows, high) > 0) != signs[0]:
        return {"status": "outside_bounds", "rate": None}
    for _ in range(112):
        mid = (low + high) / 2
        if (npv(flows, mid) > 0) == signs[0]:
            high = mid
        else:
            low = mid
    return {"status": "unique", "rate": (low + high) / 2}


def forecast(s: Scenario) -> Report:
    capital = s.investment.total()
    flows = [-capital]
    rate = (1 + s.discount) ** (D(1) / 12) - 1
    cumulative = discounted = -capital
    payback = discount_payback = None
    periods = []
    years: list[Report] = []
    gross = cost = D(0)
    for i in range(s.months):
        year, month = divmod(s.start.month - 1 + i, 12)
        when = date(s.start.year + year, month + 1, 1)
        t = D(i) / 12
        volume = (
            s.volume
            * (1 + s.growth) ** t
            * s.eligibility
            * s.adoption
            * min(D(1), D(i + 1) / s.ramp_months)
        )
        minute = s.hourly * (1 + s.labor_change) ** t / 60
        benefit = s.manual_minutes * minute * s.realization
        human = (
            s.oversight
            + s.review_rate * s.review
            + (1 - s.success) * (s.manual_minutes + s.correction)
        ) * minute
        infra = (1 + s.infrastructure_change) ** t
        variable = (
            human
            + s.inference * (1 + s.model_change) ** t
            + s.infrastructure_task * infra
        )
        fixed = s.fixed.total() + s.fixed.infrastructure * (infra - 1)
        b = volume * benefit
        c = volume * variable + fixed
        gross += b
        cost += c
        net = b - c
        flows.append(net)
        cumulative += net
        discounted += net / (1 + rate) ** (i + 1)
        if cumulative >= 0 and payback is None and gross > 0:
            payback = i + 1
        if discounted >= 0 and discount_payback is None and gross > 0:
            discount_payback = i + 1
        periods.append(
            {
                "month": when,
                "attempts": volume,
                "verified": volume * s.success,
                "human": volume * human,
                "variable_unit": variable,
                "fixed": fixed,
                "benefit": b,
                "expense": c,
                "tco": c + (capital if i == 0 else D(0)),
                "flow": net,
                "cumulative": cumulative,
                "discounted_balance": discounted,
                "break_even_attempts": fixed / (benefit - variable)
                if benefit > variable
                else None,
            }
        )
        if i % 12 == 0:
            years.append(
                {
                    "year": i // 12 + 1,
                    "benefit": D(0),
                    "expense": D(0),
                    "investment": capital if i == 0 else D(0),
                }
            )
        years[-1]["benefit"] += b
        years[-1]["expense"] += c
        years[-1]["tco"] = years[-1]["expense"] + years[-1]["investment"]
        years[-1]["net"] = years[-1]["benefit"] - years[-1]["tco"]
    root = irr(flows)
    return dict(
        kind="illustrative economic projection",
        assumptions=s.model_dump(),
        **economics(gross, cost, capital),
        npv=npv(flows, rate),
        irr_monthly=root,
        irr_annual=(1 + root["rate"]) ** 12 - 1 if root["rate"] is not None else None,
        payback_month=payback,
        break_even_month=periods[payback - 1]["month"] if payback else None,
        discounted_payback_month=discount_payback,
        monthly=periods,
        annual=years,
        realized_cash=None,
    )


def scenarios(base: Scenario) -> Report:
    def run(**changes: object) -> Report:
        return forecast(Scenario.model_validate(base.model_dump() | changes))

    middle = run()
    sensitivity = []
    for name in (
        "volume",
        "eligibility",
        "adoption",
        "success",
        "realization",
        "hourly",
        "review",
        "correction",
        "manual_minutes",
        "inference",
        "infrastructure_task",
        "discount",
        "fixed",
        "investment",
    ):
        for factor in (D(".8"), D("1.2")):
            value = getattr(base, name)
            modified: object
            if name in ("fixed", "investment"):
                modified = {
                    k: v * factor if isinstance(v, D) else v
                    for k, v in value.model_dump().items()
                }
            else:
                modified = value * factor
                if name in ("eligibility", "adoption", "success", "realization"):
                    modified = min(D(1), modified)
                if name == "discount":
                    modified = max(D("-.99"), min(D(2), modified))
            trial = run(**{name: modified})
            sensitivity.append(
                {
                    "parameter": name,
                    "value": modified,
                    "delta_npv": trial["npv"] - middle["npv"],
                    "roi": trial["loaded_roi"],
                    "payback": trial["payback_month"],
                    "break_even_attempts": trial["monthly"][0]["break_even_attempts"],
                }
            )

    def ranking(metric: str) -> list[str]:
        initial = middle[metric]
        if initial is None:
            return []
        key = "roi" if metric == "loaded_roi" else "payback"
        effects: Report = {}
        for item in sensitivity:
            value = item[key]
            if value is not None:
                effects[item["parameter"]] = max(
                    effects.get(item["parameter"], 0), abs(value - initial)
                )
        return sorted(effects, key=lambda k: effects[k], reverse=True)

    return {
        "roi_drivers": ranking("loaded_roi"),
        "payback_drivers": ranking("payback_month"),
        "no_payback_trials": [
            item["parameter"] for item in sensitivity if item["payback"] is None
        ],
        "base": middle,
        "conservative": run(
            adoption=base.adoption / 3,
            success=base.success * D(".8"),
            realization=base.realization / 2,
        ),
        "aggressive": run(
            adoption=min(D(1), base.adoption * D("1.4")),
            success=min(D(1), base.success + D(".03")),
            realization=min(D(1), base.realization + D(".15")),
        ),
        "sensitivity": sorted(
            sensitivity, key=lambda x: abs(x["delta_npv"]), reverse=True
        ),
    }
