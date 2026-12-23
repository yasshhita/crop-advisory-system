import React from "react";

export const SOILS = [
  ["alluvial", "Alluvial", "#b3935f"],
  ["black", "Black", "#2f2b2a"],
  ["red", "Red", "#a03a24"],
  ["laterite", "Laterite", "#c4622d"],
  ["sandy", "Sandy", "#dfbd82"],
  ["saline", "Saline", "#cdc8ba"],
  ["mountain", "Mountain", "#65503a"],
  ["peaty", "Peaty", "#44352d"],
];
const SEASONS = [["kharif", "Kharif, June to October"], ["rabi", "Rabi, October to March"], ["zaid", "Zaid, March to June"]];
const WATER = [["rainfed", "Rain only"], ["limited", "Some irrigation"], ["assured", "Full irrigation"]];
const GOALS = [
  ["max_yield", "Highest yield"], ["high_value", "Higher-value crop"], ["low_water", "Use less water"],
  ["low_cost", "Low input cost"], ["quick_harvest", "Quick harvest"], ["soil_health", "Improve the soil"],
];

function Select({ label, value, onChange, items, blank }) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {blank && <option value="">{blank}</option>}
        {items.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
      </select>
    </label>
  );
}

export default function FarmForm({ farm, setFarm, options, busy, onSubmit }) {
  const set = (key) => (value) => setFarm({ ...farm, [key]: value });
  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      <div className="wrap fields">
        <Select label="State" value={farm.state} onChange={set("state")} items={options.states.map((s) => [s.code, s.name])} />
        <Select label="Season" value={farm.season} onChange={set("season")} items={SEASONS} />
        <Select label="Water" value={farm.irrigation} onChange={set("irrigation")} items={WATER} />
        <Select label="Goal" value={farm.goal} onChange={set("goal")} items={GOALS} />
        <label className="field">
          <span>Area in acres</span>
          <input type="number" min="0.1" max="1000" step="0.1" required value={farm.area_acres} onChange={(e) => set("area_acres")(e.target.value)} />
        </label>
        <label className="field">
          <span>Soil pH, if known</span>
          <input type="number" min="3" max="11" step="0.1" placeholder="From soil test" value={farm.ph} onChange={(e) => set("ph")(e.target.value)} />
        </label>
        <Select label="Last crop, if any" value={farm.previous_crop} onChange={set("previous_crop")} blank="Not sure" items={options.crops.map((c) => [c.id, c.name])} />
        <button type="submit" disabled={busy}>{busy ? "Finding crops" : "Find crops"}</button>
      </div>
      <fieldset className="ground">
        <legend className="wrap">Which soil is closest to yours?</legend>
        <div className="strata">
          {SOILS.map(([id, name, color]) => (
            <label key={id} className={`soil ${["sandy", "saline", "alluvial"].includes(id) ? "pale" : ""}`} style={{ "--soil": color }}>
              <input type="radio" name="soil" value={id} checked={farm.soil === id} onChange={() => set("soil")(id)} />
              <span>{name}</span>
            </label>
          ))}
        </div>
      </fieldset>
    </form>
  );
}
