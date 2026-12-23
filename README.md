# Crop Advisory System

Recommends crops for an Indian farm from its soil, state, season, water and yield goal, explains every score, and uses a local Qwen model to write the advice.

**Stack:** FastAPI, React, Pydantic AI, Ollama (Qwen 2.5)

- 30 crops, 30 states and union territories, 8 soil types
- Transparent scoring: soil, water, temperature, region and goal
- Structured LLM output, checked for invented crops, doses and prices
- Keeps working when the model is offline, and tells the user which one answered

```
React form -> FastAPI -> rules engine (about 1 ms) -> ranked crops with reasons
                  |
                  +-> Pydantic AI -> Ollama (Qwen) -> checked advice, or rules-based fallback
```

**Run on Windows:** `powershell -ExecutionPolicy Bypass -File start.ps1`, then open http://localhost:8000. API docs are at `/docs`.

**Test:** `cd backend`, then `.\.venv\Scripts\python -m pytest`

See [GUIDE.md](GUIDE.md) for setup, deployment and how each part works.

Climate and crop figures are approximate, hand-compiled planning values. They are not a substitute for a soil test or local agronomic advice.
