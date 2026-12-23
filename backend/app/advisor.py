"""LLM layer: Qwen, served by Ollama, called through Pydantic AI.

The engine has already chosen the crops. Qwen only explains them, and its answer
is checked before anyone sees it. If anything fails, a rules-based answer is used.
"""
import asyncio
import logging
import re
import time
from collections import OrderedDict
from dataclasses import dataclass

from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider

from .config import settings
from .engine import states
from .schemas import CropResult, FarmInput, Insight, InsightResponse

log = logging.getLogger("advisor")

INSTRUCTIONS = """You are an agronomist advising a farmer in India.
Use ONLY the facts given. Recommend one crop from the shortlist, normally the top one.
Write short, plain English sentences.
Do not give any fertiliser, pesticide or seed quantity, and do not mention prices.
If water, soil or temperature is weak, say so honestly."""

DOSE = re.compile(r"\d[\d.,\-\s]*(kg|g|gm|grams?|ml|l|litres?|liters?|bags?|ppm|₹|rs\.?|rupees)\b|(₹|\brs\.?)\s*\d", re.I)


@dataclass
class Shortlist:
    names: list[str]


agent: Agent[Shortlist, Insight] = Agent(
    output_type=NativeOutput(Insight),  # Ollama constrains decoding to the JSON schema
    deps_type=Shortlist,
    instructions=INSTRUCTIONS,
    retries=1,
)


@agent.output_validator
def check(ctx: RunContext[Shortlist], out: Insight) -> Insight:
    """A valid shape is not the same as a safe answer, so check the content too."""
    names = {n.lower(): n for n in ctx.deps.names}
    if out.recommended_crop.strip().lower() not in names:
        raise ModelRetry(f"recommended_crop must be one of: {', '.join(ctx.deps.names)}")
    out.recommended_crop = names[out.recommended_crop.strip().lower()]
    if DOSE.search(" ".join([out.summary, *out.why, *out.action_plan, *out.watch_out])):
        raise ModelRetry("Remove every quantity, dose and price.")
    return out


def build_prompt(farm: FarmInput, top: list[CropResult]) -> str:
    lines = [
        f"Farm: {states()[farm.state]['name']}, {farm.soil.value} soil, {farm.season.value} season, "
        f"{farm.irrigation.value} water, goal: {farm.goal.value.replace('_', ' ')}.",
        "Shortlist, best first:",
    ]
    for i, c in enumerate(top, 1):
        facts = "; ".join(f"{f.name.lower()}: {f.reason}" for f in c.factors)
        lines.append(f"{i}. {c.name} (score {c.score}/100). {facts}."
                     + (f" Notes: {'; '.join(c.adjustments)}." if c.adjustments else ""))
        lines.append(f"   Steps: {'; '.join(c.tips)}. Risks: {'; '.join(c.risks)}.")
    return "\n".join(lines)


def rules_insight(top: list[CropResult]) -> Insight:
    best = top[0]
    strong = sorted(best.factors, key=lambda f: -f.score * f.weight)[:3]
    weakest = min(best.factors, key=lambda f: f.score)
    opening = {
        "Strong match": f"{best.name} is a strong match for this field.",
        "Workable": f"{best.name} is the best option here, with some limits.",
        "Risky": f"{best.name} scores highest, but every option here is risky.",
    }[best.verdict]
    second = f" The weakest point is {weakest.name.lower()}: {weakest.reason[0].lower() + weakest.reason[1:]}." if weakest.score < 80 else ""
    return Insight(recommended_crop=best.name, summary=opening + second, why=[f.reason for f in strong],
                   action_plan=best.tips[:4], watch_out=best.risks[:2])


class Advisor:
    def __init__(self) -> None:
        self.enabled = bool(settings.ollama_base_url)
        self.model = None
        if self.enabled:
            base = settings.ollama_base_url.rstrip("/")
            base = base if base.endswith("/v1") else base + "/v1"
            self.model = OllamaModel(settings.ollama_model, provider=OllamaProvider(base_url=base))
        self._cache: OrderedDict[str, Insight] = OrderedDict()
        self._lock = asyncio.Lock()  # small machines run one generation at a time

    async def advise(self, farm: FarmInput, ranked: list[CropResult]) -> InsightResponse:
        start = time.perf_counter()
        top = ranked[:3]

        def reply(insight: Insight, source: str, cached: bool = False, note: str | None = None) -> InsightResponse:
            return InsightResponse(insight=insight, source=source, cached=cached, note=note,
                                   model=settings.ollama_model if source == "llm" else None,
                                   latency_ms=round((time.perf_counter() - start) * 1000, 1))

        if not self.enabled:
            return reply(rules_insight(top), "rules", note="No local model is connected to this server.")

        key = build_prompt(farm, top)  # everything the model sees, so equal prompts share an answer
        try:
            async with asyncio.timeout(settings.llm_timeout_seconds):
                async with self._lock:
                    if key in self._cache:
                        self._cache.move_to_end(key)
                        return reply(self._cache[key], "llm", cached=True)
                    result = await agent.run(
                        key, model=self.model, deps=Shortlist([c.name for c in top]),
                        model_settings={"temperature": 0.2, "max_tokens": settings.llm_max_tokens},
                    )
                    self._cache[key] = result.output
                    if len(self._cache) > settings.cache_size:
                        self._cache.popitem(last=False)
                    return reply(result.output, "llm")
        except Exception as exc:  # advice must survive any model failure
            log.warning("LLM failed, using rules: %s: %s", type(exc).__name__, exc)
            return reply(rules_insight(top), "rules", note="The local model did not give a usable answer in time.")
