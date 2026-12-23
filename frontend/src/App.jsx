import React, { useEffect, useRef, useState } from "react";
import { getInsight, getOptions, getRecommendation } from "./api.js";
import FarmForm, { SOILS } from "./FarmForm.jsx";
import { CropDetail, CropList, Insight } from "./Results.jsx";

const START = { state: "MP", soil: "black", season: "rabi", irrigation: "limited", goal: "max_yield", area_acres: "2", ph: "", previous_crop: "" };

const toPayload = (f) => ({
  ...f,
  area_acres: Number(f.area_acres),
  ph: f.ph === "" ? null : Number(f.ph),
  previous_crop: f.previous_crop || null,
});

export default function App() {
  const [farm, setFarm] = useState(START);
  const [options, setOptions] = useState({ states: [], crops: [] });
  const [result, setResult] = useState(null); // { data, farm } - farm as it was when submitted
  const [selected, setSelected] = useState(null);
  const [insight, setInsight] = useState({ status: "idle" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(null);
  const resultsRef = useRef(null);

  const loadOptions = () => getOptions().then((o) => { setOptions(o); setError(""); }).catch((e) => setError(e.message));
  useEffect(() => { loadOptions(); }, []);

  async function loadInsight(payload, signal) {
    setInsight({ status: "loading" });
    try {
      setInsight({ status: "done", data: await getInsight(payload, signal) });
    } catch (e) {
      if (e.name !== "AbortError") setInsight({ status: "error", error: e.message });
    }
  }

  async function submit() {
    pending.current?.abort(); // a newer request replaces an older one
    const controller = (pending.current = new AbortController());
    const payload = toPayload(farm);
    setBusy(true);
    setError("");
    try {
      const data = await getRecommendation(payload, controller.signal);
      setResult({ data, payload });
      setSelected(data.crops[0].id);
      requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ block: "start" }));
      loadInsight(payload, controller.signal); // slower, so it must not block the ranking
    } catch (e) {
      if (e.name !== "AbortError") setError(e.message);
    } finally {
      if (pending.current === controller) setBusy(false);
    }
  }

  const crop = result?.data.crops.find((c) => c.id === selected);
  const soil = SOILS.find(([id]) => id === (result?.payload.soil ?? farm.soil));

  return (
    <>
      <header className="sky">
        <div className="wrap">
          <h1>What should you grow next?</h1>
          <p>Describe your field. We compare 30 crops against its soil, rain and temperature.</p>
        </div>
        <FarmForm farm={farm} setFarm={setFarm} options={options} busy={busy} onSubmit={submit} />
      </header>
      <main className="wrap" ref={resultsRef}>
        {error && <p className="error" role="alert">{error} {options.states.length === 0 && <button type="button" className="link" onClick={loadOptions}>Reload the form</button>}</p>}
        {!result && !error && <p className="empty">Set your state, season and soil, then select Find crops. You'll see the five best crops and the reasons behind each score.</p>}
        {result && crop && (
          <>
            <Insight state={insight} risky={result.data.crops[0].verdict === "Risky"} onRetry={() => loadInsight(result.payload)} />
            <h2 className="results-title">Best crops for {soil[1].toLowerCase()} soil in {result.data.state_name}, {result.payload.season}</h2>
            <div className="results">
              <CropList crops={result.data.crops} selected={selected} onSelect={setSelected} />
              <CropDetail crop={crop} area={result.payload.area_acres} />
            </div>
          </>
        )}
      </main>
      <footer className="wrap">
        Uses approximate state averages, not a forecast or a soil test. Confirm fertiliser doses against your Soil Health Card, and crop choice with your local Krishi Vigyan Kendra.
      </footer>
    </>
  );
}
