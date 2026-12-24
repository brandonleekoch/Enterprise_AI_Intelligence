from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

type Rate = Annotated[float, Field(ge=0, le=1)]
type Positive = Annotated[float, Field(gt=0, le=1000000)]
# customers, vendors, employees, order families, transactions per family
SCALES = {
    "smoke": (120, 24, 60, 600, 3),
    "development": (25000, 250, 500, 50000, 3),
    "enterprise": (100000, 1000, 2500, 250000, 4),
}


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    profile: Literal["smoke", "development", "enterprise"] = "smoke"
    seed: int = Field(default=42, ge=0, lt=2**31)
    months: int = Field(default=36, ge=6, le=240)
    prevalence: Rate = 0.26
    correlation: Rate = 0.32
    severe: Rate = 0.08
    complex_rate: Rate = 0.25
    minutes: Positive = 19.0
    experience_years: Positive = 5.0
    hourly_cents: Positive = 3800.0
    error_rate: Rate = 0.06
    rework_rate: Rate = 0.72
    correction_minutes: Positive = 12.0
    escalation_rate: Rate = 0.08
    impact_cents: Positive = 45000.0
    sla_rate: Rate = 0.91
