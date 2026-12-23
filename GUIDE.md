# Guide: run it, deploy it, explain it

## 1. Run it on your laptop

You need Python 3.11+, Node 22+ and Ollama.

```powershell
ollama pull qwen2.5:3b
powershell -ExecutionPolicy Bypass -File start.ps1
```

Open http://localhost:8000 and select **Find crops**. The line under the advice says whether Qwen or the rules engine wrote it.

If it says the model did not answer, check that `ollama list` shows `qwen2.5:3b`. On a slow laptop, run `ollama pull qwen2.5:1.5b`, set `OLLAMA_MODEL=qwen2.5:1.5b` in `backend\.env`, and restart.

## 2. Deploy the always-on version (Render, free)

1. Create an empty GitHub repository called `crop-advisory-system`.
2. In the project folder, run (with your own username):

```powershell
git init -b main
git add .
git commit -m "Crop Advisory System"
git remote add origin https://github.com/YOUR-USERNAME/crop-advisory-system.git
git push -u origin main
```

3. In Render choose **New**, then **Blueprint**, pick the repository and apply it. `render.yaml` holds all the settings.
4. When the build finishes, open the link Render shows.

Render's free service has 512 MB of memory. Qwen 3B needs several times that, so this version uses the rules engine and says so on the page. It sleeps after 15 idle minutes and takes about a minute to wake, so open it before an interview.

## 3. Show the public link with real Qwen

With the app running on your laptop, open a second terminal:

```powershell
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8000
```

It prints a public `trycloudflare.com` link to the full app. The link works while both windows are open and changes each time. Share port 8000 (the app), never 11434: Ollama has no login of its own.

For a permanent Qwen version, use any server with about 8 GB of memory and Docker, and run `docker compose up --build -d`.

## 4. How it is built, step by step

**Step 1: Data** (`backend/app/data`). `crops.json` stores each crop's soil fit, temperature range, water need, pH range, duration, yield range and main states. `states.json` stores seasonal rain and temperature. Changing data needs no code change.

**Step 2: Contracts** (`schemas.py`). Pydantic models define every request and response. Bad input gets a 422 error before any logic runs. There is no free-text field, so a user cannot inject a prompt.

**Step 3: Scoring** (`engine.py`). Crops outside the season are removed. The rest get a weighted score: soil 25, water 25, temperature 20, goal 20, region 10.

- Water = usable rain + stored soil moisture + irrigation, divided by the crop's need.
- If soil, water or temperature is below 60%, the whole score is cut. This follows Liebig's law of the minimum: the scarcest factor limits growth. Without it, a good average could recommend rice in a rain-fed desert.
- pH, waterlogging and the previous crop then adjust the score.

**Step 4: LLM** (`advisor.py`). Qwen receives the top three crops and their facts, and explains them. It does not pick from its own memory. Four protections apply:

1. `NativeOutput(Insight)` sends a JSON schema, and Ollama only lets the model produce matching JSON.
2. A validator rejects crops outside the shortlist, and any dose or price. The model gets one retry.
3. A timeout and fallback return rules-based advice if anything fails.
4. A cache returns repeat answers instantly, and a lock runs one generation at a time.

**Step 5: API** (`main.py`). `/api/recommend` is instant and `/api/insight` is slower. They are separate so the ranking appears while the advice is being written. `/api/insight` recomputes the ranking itself instead of trusting facts sent by the browser.

**Step 6: Frontend** (`frontend/src`). `App.jsx` holds state, `FarmForm.jsx` the inputs, `Results.jsx` the output. A new search cancels the old one, so late replies cannot overwrite newer results.

**Step 7: Tests** (`backend/tests`). They cover known crop pairings, all 12,960 input combinations, bad input, and LLM failures using a stand-in Ollama server.

**Step 8: Packaging** (`Dockerfile`). Node builds React, then a small Python image serves the site and the API together. One origin means no CORS setup and one service to deploy.

## 5. Check the resume lines

| Resume line | Status |
|---|---|
| FastAPI, React, Pydantic AI, Qwen via Ollama | True of this code |
| Soil type, location and yield goals | True of this code |
| 20+ crop categories | There are 30 crops in 9 categories, so "30 crops" is the accurate wording |
| Advice in under 3 seconds | **Not proven.** Depends on your hardware, so measure it |
| 100% fewer external API calls | True when Qwen runs locally. It means none are made, not that you measured a drop |

With the app running, measure the time from the `backend` folder:

```powershell
.\.venv\Scripts\python scripts\benchmark.py
```

Put the median you get on the resume. If it is above 3 seconds, try `qwen2.5:1.5b`, or write "ranked results in milliseconds, with local LLM explanations".

## 6. Questions to expect

**Why not let the LLM choose the crop?** It can invent facts and change its answer between runs. Rules are repeatable, testable and explainable. The LLM does what it is good at, which is wording.

**Why Pydantic AI and not a plain HTTP call?** It gives typed output, validation and automatic retry with the error message, instead of hand-written JSON parsing.

**Is this RAG?** Not in the usual sense, as there is no embedding search. It does ground the model: relevant facts are selected by rules and put in the prompt.

**Is it machine learning?** The ranking is not a trained model. It is a weighted scoring system, chosen because there was no reliable labelled dataset and farmers need reasons.

**What breaks first at scale?** Generation, because one model serves one request at a time. Next steps: a queue, a shared Redis cache, and a GPU server such as vLLM.

**Weakest part?** Climate data is a state average. District weather data and Soil Health Card values would improve it most.
