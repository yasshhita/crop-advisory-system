"""Rules engine: scores every crop for one farm and explains each score.

No LLM here. The same input always gives the same ranking, it runs in about a
millisecond, and every number can be traced to app/data/*.json.
"""
import json
from functools import lru_cache
from pathlib import Path

from .schemas import CropResult, Factor, FarmInput

DATA = Path(__file__).parent / "data"
WEIGHTS = {"Soil": 25, "Water": 25, "Temperature": 20, "Region": 10, "Goal": 20}
QUINTAL_PER_ACRE = 4.047  # 1 tonne/hectare = 10 quintal / 2.471 acre

# Share of rain a crop can use, and moisture (mm) the soil carries into rabi.
SOIL_WATER = {
    "alluvial": (0.70, 130), "black": (0.75, 180), "red": (0.60, 80),
    "laterite": (0.55, 80), "sandy": (0.50, 40), "saline": (0.55, 80),
    "mountain": (0.60, 120), "peaty": (0.75, 180),
}
# Share of the shortfall that irrigation can fill.
IRRIGATION_COVER = {"rainfed": 0.0, "limited": 0.5, "assured": 1.0}


@lru_cache
def crops() -> dict[str, dict]:
    return {c["id"]: c for c in json.loads((DATA / "crops.json").read_text("utf-8"))}


@lru_cache
def states() -> dict[str, dict]:
    return {s["code"]: s for s in json.loads((DATA / "states.json").read_text("utf-8"))}


def clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def is_annual(crop: dict) -> bool:
    return "annual" in crop["seasons"]


def in_season(crop: dict, season: str) -> bool:
    # Year-long crops are planted from late winter through the start of the monsoon.
    return season in crop["seasons"] or (is_annual(crop) and season in ("zaid", "kharif"))


def water_supply(farm: FarmInput, state: dict, crop: dict) -> tuple[float, float]:
    """Return (seasonal rain in mm, share of the crop's water need that is met)."""
    usable, stored = SOIL_WATER[farm.soil.value]
    rain = state["rain_mm"]
    season_rain = sum(rain.values()) if is_annual(crop) else rain[farm.season.value]
    supply = season_rain * usable
    if farm.season.value == "rabi":
        supply += stored * min(1, rain["kharif"] / 700)
    shortfall = max(0, crop["water_mm"] - supply)
    supply += shortfall * IRRIGATION_COVER[farm.irrigation.value]
    return season_rain, clamp(supply / crop["water_mm"])


def temperature(farm: FarmInput, state: dict, crop: dict) -> tuple[float, float]:
    temps = state["mean_temp_c"]
    mean = sum(temps.values()) / 3 if is_annual(crop) else temps[farm.season.value]
    low, high = crop["temp_c"]
    distance = max(low - mean, mean - high, 0)
    return mean, clamp(1 - distance / 8)


def goal_score(goal: str, crop: dict, growing: float) -> tuple[float, str]:
    if goal == "max_yield":
        return growing, "How close this farm can get to the crop's full yield"
    if goal == "low_water":
        return clamp(1 - (crop["water_mm"] - 200) / 800), f"Needs about {crop['water_mm']} mm of water"
    if goal == "quick_harvest":
        return clamp(1 - (crop["duration_days"] - 60) / 120), f"Ready in about {crop['duration_days']} days"
    if goal == "low_cost":
        return {1: 1.0, 2: 0.55, 3: 0.1}[crop["cost"]], f"{['Low', 'Medium', 'High'][crop['cost'] - 1]} input cost"
    if goal == "high_value":
        return {1: 0.2, 2: 0.6, 3: 1.0}[crop["value"]], f"{['Low', 'Medium', 'High'][crop['value'] - 1]} value per unit sold"
    legume = "legume" in crop["flags"]
    return (1.0, "Legume that adds nitrogen to the soil") if legume else (0.25, "Does not add nitrogen to the soil")


def score_crop(crop: dict, farm: FarmInput, state: dict) -> CropResult:
    soil = crop["soil_fit"][farm.soil.value]
    rain, water = water_supply(farm, state, crop)
    mean_temp, temp = temperature(farm, state, crop)
    # crop["states"] lists main growing states first, so earlier means better proven there.
    grown = crop["states"]
    region = 1 - 0.3 * grown.index(farm.state) / len(grown) if farm.state in grown else 0.3
    growing = min(soil, water, temp)  # the scarcest factor limits growth (Liebig's law)
    goal, goal_reason = goal_score(farm.goal.value, crop, growing)

    parts = {
        "Soil": (soil, f"{'Suits' if soil >= .8 else 'Acceptable on' if soil >= .5 else 'Poor fit for'} {farm.soil.value} soil"),
        "Water": (water, f"About {round(water * 100)}% of its {crop['water_mm']} mm water need is covered"),
        "Temperature": (temp, f"Average {mean_temp:.0f}°C, prefers {crop['temp_c'][0]:.0f}-{crop['temp_c'][1]:.0f}°C"),
        "Region": (region, f"{'Widely grown' if region > .3 else 'Not a major crop'} in {state['name']}"),
        "Goal": (goal, goal_reason),
    }
    total = sum(WEIGHTS[k] * v for k, (v, _) in parts.items())
    notes: list[str] = []

    # A good average must not hide one factor that would kill the crop.
    if growing < 0.6:
        total *= 0.55 + 0.75 * growing
        weakest = min(("Soil", soil), ("Water", water), ("Temperature", temp), key=lambda p: p[1])[0]
        notes.append(f"Marked down: {weakest.lower()} is a limiting factor")
    if rain > 2.2 * crop["water_mm"] and "flood" not in crop["flags"]:
        total -= 10
        notes.append("Marked down: heavy rain, needs strong drainage")
    if farm.ph is not None:
        low, high = crop["ph"]
        off = max(low - farm.ph, farm.ph - high, 0)
        if off:
            total -= min(30, 8 + 12 * off)
            notes.append(f"Marked down: pH {farm.ph:g} is outside {low:g}-{high:g}")
    previous = crops().get(farm.previous_crop or "")
    if previous:
        if previous["id"] == crop["id"]:
            total -= 12
            notes.append("Marked down: same crop twice builds up pests")
        elif "solanum" in previous["flags"] and "solanum" in crop["flags"]:
            total -= 8
            notes.append("Marked down: shares diseases with the previous crop")
        elif ("legume" in previous["flags"]) != ("legume" in crop["flags"]):
            total += 4
            notes.append(f"Marked up: good rotation after {previous['name'].lower()}")

    score = round(max(0, min(100, total)))
    low, high = crop["yield_t_ha"]
    per_acre = tuple(
        round((low + (high - low) * clamp(growing + d)) * min(1, growing / 0.6) * QUINTAL_PER_ACRE, 1)
        for d in (-0.35, 0.0)
    )
    return CropResult(
        id=crop["id"], name=crop["name"], hindi=crop["hindi"], category=crop["category"], score=score,
        verdict="Strong match" if score >= 75 else "Workable" if score >= 55 else "Risky",
        factors=[Factor(name=k, score=round(v * 100), weight=WEIGHTS[k], reason=r) for k, (v, r) in parts.items()],
        adjustments=notes, duration_days=crop["duration_days"], water_need_mm=crop["water_mm"],
        yield_quintal_per_acre=per_acre,
        total_yield_quintal=tuple(round(y * farm.area_acres, 1) for y in per_acre),
        npk_kg_per_ha=crop["npk_kg_ha"], risks=crop["risks"], tips=crop["tips"],
    )


def recommend(farm: FarmInput, limit: int = 5) -> tuple[list[CropResult], int]:
    state = states()[farm.state]
    candidates = [c for c in crops().values() if in_season(c, farm.season.value)]
    ranked = sorted((score_crop(c, farm, state) for c in candidates), key=lambda r: (-r.score, r.name))
    return ranked[:limit], len(candidates)
