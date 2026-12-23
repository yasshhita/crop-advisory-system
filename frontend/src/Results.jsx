import React from "react";

const range = ([low, high]) => (low === high ? `${low}` : `${low} to ${high}`);

export function CropList({ crops, selected, onSelect }) {
  return (
    <ol className="crops">
      {crops.map((c) => (
        <li key={c.id}>
          <button type="button" aria-pressed={c.id === selected} onClick={() => onSelect(c.id)}>
            <span className="crop-name">{c.name} <span lang="hi">{c.hindi}</span></span>
            <span className="crop-score">{c.score}</span>
            <span className="crop-verdict">{c.verdict}</span>
          </button>
        </li>
      ))}
    </ol>
  );
}

export function CropDetail({ crop, area }) {
  return (
    <article className="detail" aria-live="polite">
      <h2>{crop.name}: why it scored {crop.score}</h2>
      <table className="factors">
        <thead className="sr"><tr><th>Factor</th><th>Score out of 100</th><th>Reason</th></tr></thead>
        <tbody>
          {crop.factors.map((f) => (
            <tr key={f.name}>
              <th scope="row">{f.name}</th>
              <td><div className="bar"><i style={{ width: `${Math.max(f.score, 2)}%` }} className={f.score < 60 ? "low" : ""} /></div><b>{f.score}</b></td>
              <td>{f.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {crop.adjustments.length > 0 && <ul className="notes">{crop.adjustments.map((n) => <li key={n}>{n}</li>)}</ul>}
      <dl className="facts">
        <div><dt>Expected yield per acre</dt><dd>{range(crop.yield_quintal_per_acre)} quintal</dd></div>
        <div><dt>From your {area} acres</dt><dd>{range(crop.total_yield_quintal)} quintal</dd></div>
        <div><dt>Time to harvest</dt><dd>{crop.duration_days} days</dd></div>
        <div><dt>Typical N-P-K</dt><dd>{crop.npk_kg_per_ha} kg/ha</dd></div>
      </dl>
      <div className="columns">
        <section><h3>What to do</h3><ul>{crop.tips.map((t) => <li key={t}>{t}</li>)}</ul></section>
        <section><h3>What can go wrong</h3><ul>{crop.risks.map((t) => <li key={t}>{t}</li>)}</ul></section>
      </div>
    </article>
  );
}

export function Insight({ state, risky, onRetry }) {
  if (state.status === "idle") return null;
  if (state.status === "loading")
    return <section className="insight" role="status"><h2>Writing your advice</h2><p>The rankings below are ready to read now.</p></section>;
  if (state.status === "error")
    return <section className="insight"><h2>Advice didn't load</h2><p>{state.error} <button type="button" className="link" onClick={onRetry}>Try again</button></p></section>;
  const { insight, source, model, latency_ms, cached, note } = state.data;
  return (
    <section className="insight">
      <h2>{risky ? "No crop is a good fit here" : `Grow ${insight.recommended_crop.toLowerCase()}`}</h2>
      <p className="lead">{insight.summary}</p>
      <div className="columns three">
        <section><h3>Why it fits</h3><ul>{insight.why.map((t) => <li key={t}>{t}</li>)}</ul></section>
        <section><h3>Plan</h3><ol>{insight.action_plan.map((t) => <li key={t}>{t}</li>)}</ol></section>
        <section><h3>Watch out for</h3><ul>{insight.watch_out.map((t) => <li key={t}>{t}</li>)}</ul></section>
      </div>
      <p className="source">
        {source === "llm"
          ? `Written by ${model}, running on this server${cached ? ", from cache" : ` in ${(latency_ms / 1000).toFixed(1)} s`}.`
          : `Written by the rules engine, not AI. ${note ?? ""}`}
      </p>
    </section>
  );
}
