"""Every shape that crosses the API or comes back from the LLM."""
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Soil(str, Enum):
    alluvial = "alluvial"
    black = "black"
    red = "red"
    laterite = "laterite"
    sandy = "sandy"
    saline = "saline"
    mountain = "mountain"
    peaty = "peaty"


class Season(str, Enum):
    kharif = "kharif"
    rabi = "rabi"
    zaid = "zaid"


class Irrigation(str, Enum):
    rainfed = "rainfed"
    limited = "limited"
    assured = "assured"


class Goal(str, Enum):
    max_yield = "max_yield"
    high_value = "high_value"
    low_water = "low_water"
    low_cost = "low_cost"
    quick_harvest = "quick_harvest"
    soil_health = "soil_health"


class FarmInput(BaseModel):
    """What the farmer tells us. No free text, so nothing can inject a prompt."""
    model_config = ConfigDict(extra="forbid")

    state: str = Field(pattern=r"^[A-Z]{2}$", examples=["MP"])
    soil: Soil
    season: Season
    irrigation: Irrigation
    goal: Goal
    area_acres: float = Field(default=1, gt=0, le=1000)
    ph: float | None = Field(default=None, ge=3, le=11)
    previous_crop: str | None = Field(default=None, max_length=30)


class Factor(BaseModel):
    name: Literal["Soil", "Water", "Temperature", "Region", "Goal"]
    score: int = Field(ge=0, le=100)
    weight: int
    reason: str


class CropResult(BaseModel):
    id: str
    name: str
    hindi: str
    category: str
    score: int
    verdict: Literal["Strong match", "Workable", "Risky"]
    factors: list[Factor]
    adjustments: list[str]
    duration_days: int
    water_need_mm: int
    yield_quintal_per_acre: tuple[float, float]
    total_yield_quintal: tuple[float, float]
    npk_kg_per_ha: str
    risks: list[str]
    tips: list[str]


class Recommendation(BaseModel):
    state_name: str
    crops: list[CropResult]
    considered: int
    engine_ms: float


class Insight(BaseModel):
    """The LLM must return exactly this. Pydantic AI enforces it."""
    recommended_crop: str = Field(description="Exact name of one crop from the shortlist")
    summary: str = Field(description="Two short sentences for the farmer, plain words")
    why: list[str] = Field(min_length=2, max_length=3, description="Reasons drawn from the facts")
    action_plan: list[str] = Field(min_length=3, max_length=4, description="Steps in order")
    watch_out: list[str] = Field(min_length=1, max_length=2, description="Main risks")


class InsightResponse(BaseModel):
    insight: Insight
    source: Literal["llm", "rules"]
    model: str | None
    cached: bool
    latency_ms: float
    note: str | None = None
