"""HTTP layer: routes, validation and serving the built React app."""
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from .advisor import Advisor
from .config import settings
from .engine import crops, recommend, states
from .schemas import FarmInput, InsightResponse, Recommendation

app = FastAPI(title="Crop Advisory System", version="1.0.0",
              description="India-specific crop recommendations with explainable scores.")
advisor = Advisor()


def validate(farm: FarmInput) -> None:
    if farm.state not in states():
        raise HTTPException(422, f"Unknown state code: {farm.state}")
    if farm.previous_crop and farm.previous_crop not in crops():
        raise HTTPException(422, f"Unknown previous crop: {farm.previous_crop}")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "crops": len(crops()), "llm_enabled": advisor.enabled,
            "model": settings.ollama_model if advisor.enabled else None}


@app.get("/api/options")
def options() -> dict:
    """Lists the form needs, so the frontend never hardcodes data."""
    return {"states": [{"code": s["code"], "name": s["name"]} for s in states().values()],
            "crops": [{"id": c["id"], "name": c["name"]} for c in sorted(crops().values(), key=lambda c: c["name"])]}


@app.post("/api/recommend", response_model=Recommendation)
def post_recommend(farm: FarmInput) -> Recommendation:
    validate(farm)
    start = time.perf_counter()
    ranked, considered = recommend(farm)
    return Recommendation(state_name=states()[farm.state]["name"], crops=ranked, considered=considered,
                          engine_ms=round((time.perf_counter() - start) * 1000, 2))


@app.post("/api/insight", response_model=InsightResponse)
async def post_insight(farm: FarmInput) -> InsightResponse:
    """Slower call. The server re-ranks, so a client cannot feed the model fake facts."""
    validate(farm)
    ranked, _ = recommend(farm)
    return await advisor.advise(farm, ranked)


if Path(settings.static_dir).is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="web")
