"""USD assumptions. No implicit market prices or payroll reductions."""

from datetime import date
from decimal import Decimal as D
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from intelligence.core.contracts import Contract

type Amount = Annotated[D, Field(ge=0, max_digits=20, decimal_places=10)]
type Fraction = Annotated[D, Field(ge=0, le=1)]
type Change = Annotated[D, Field(gt=-1, le=2)]


class Tariff(Contract):
    provider: str
    model: str
    start: date
    end: date | None = None
    input_million: Amount | None = None
    output_million: Amount | None = None
    request: Amount | None = None
    compute_second: Amount | None = None
    retrieval: Amount | None = None
    embedding_query: Amount | None = None
    network_gb: Amount | None = None
    orchestration: Amount | None = None

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.end and self.end <= self.start:
            raise ValueError("empty tariff period")
        return self


class Fixed(Contract):
    infrastructure: Amount
    database_storage: Amount
    licenses: Amount
    maintenance: Amount
    monitoring: Amount
    governance_security: Amount
    support: Amount

    def total(self) -> D:
        return sum((v for v in self.model_dump().values() if isinstance(v, D)), D(0))


class Investment(Contract):
    development: Amount
    integration: Amount
    training: Amount

    def total(self) -> D:
        return self.development + self.integration + self.training


class Book(Contract):
    version: str = Field(min_length=1)
    basis: str = Field(min_length=1)
    tariffs: tuple[Tariff, ...]
    monthly: Fixed
    initial: Investment
    allocation: Literal["equal", "latency", "requests"] = "equal"
    oversight_minutes: Amount
    review_minutes: Amount
    correction_minutes: Amount
    fte_hours: Amount = Field(default=D(2080), gt=0)
    network_gb: dict[str, Amount] = Field(default_factory=dict)
    exposure_per_error: Amount | None = None
    valuation_basis: str | None = None
    documented_cash: Amount | None = None
    cash_basis: str | None = None

    @model_validator(mode="after")
    def evidence(self) -> Self:
        if (
            self.exposure_per_error is not None
            and not (self.valuation_basis or "").strip()
        ) or (self.documented_cash is not None and not (self.cash_basis or "").strip()):
            raise ValueError("valuation and cash require explicit evidence")
        return self

    def price(self, provider: str, model: str, when: date) -> Tariff:
        matches = [
            p
            for p in self.tariffs
            if (p.provider, p.model) == (provider, model)
            and p.start <= when
            and (p.end is None or when < p.end)
        ]
        if len(matches) > 1:
            raise ValueError("ambiguous price")
        return (
            matches[0]
            if matches
            else Tariff(provider=provider, model=model, start=when)
        )


class Scenario(Contract):
    version: str = "illustrative-1"
    basis: Literal["nominal", "real"] = "nominal"
    start: date = date(2027, 1, 1)
    months: int = Field(default=36, ge=1, le=120)
    volume: Amount = D(2000)
    eligibility: Fraction = D(".8")
    adoption: Fraction = D(".7")
    ramp_months: int = Field(default=6, ge=1)
    success: Fraction = D(".95")
    realization: Fraction = D(".75")
    hourly: Amount = D(36)
    manual_minutes: Amount = D(18)
    oversight: Amount = D(1)
    review_rate: Fraction = D(".2")
    review: Amount = D(5)
    correction: Amount = D(8)
    inference: Amount = D(".12")
    infrastructure_task: Amount = D(".08")
    fixed: Fixed = Fixed(
        infrastructure=D(500),
        database_storage=D(100),
        licenses=D(100),
        maintenance=D(700),
        monitoring=D(100),
        governance_security=D(300),
        support=D(200),
    )
    investment: Investment = Investment(
        development=D(30000), integration=D(12000), training=D(3000)
    )
    growth: Change = D(".04")
    labor_change: Change = D(".03")
    infrastructure_change: Change = D(".02")
    model_change: Change = D("-.05")
    discount: Change = D(".1")

    @model_validator(mode="after")
    def calendar(self) -> Self:
        if self.start.day != 1 or self.start.year > 9988:
            raise ValueError("use first of month with room for forecast")
        return self
