// Step 1 of a scan: pick the plant. Picture cards in groups, a search box, the plant used last time first,
// and help for people who are not sure which plant they have.
import { useState } from "react";
import type { Crop } from "../api/types";
import { PlantIcon } from "./PlantIcon";
import { CROP_GROUPS, CROP_OPTIONS, loadLastCrop, matchCrops, type CropOption } from "../lib/crops";

function CropCard({ option, selected, onPick }: { option: CropOption; selected: boolean; onPick: (crop: Crop) => void }) {
  return (
    <button type="button" role="radio" aria-checked={selected} className={selected ? "crop-card selected" : "crop-card"}
      onClick={() => onPick(option.value)}>
      <PlantIcon crop={option.value} size={44} />
      <span className="crop-name">{option.label}</span>
      {option.symptomsOnly && <span className="crop-tag">Symptoms</span>}
    </button>
  );
}

export function CropPicker({ value, onPick }: { value: Crop | null; onPick: (crop: Crop) => void }) {
  const [query, setQuery] = useState("");
  const [last] = useState(loadLastCrop);
  const matches = matchCrops(query);
  const lastOption = !query && last ? CROP_OPTIONS.find((c) => c.value === last) : undefined;

  return (
    <section className="card">
      <h2>1. Which plant is it?</h2>
      <p className="muted small">Tap your plant. You will add photos next.</p>

      <label htmlFor="crop-search" className="visually-hidden">Search plants</label>
      <input id="crop-search" type="search" className="crop-search" placeholder="Search, for example tomato or calathea"
        value={query} onChange={(e) => setQuery(e.target.value)} autoComplete="off" />

      {lastOption && (
        <div>
          <h3 className="choices-title" id="crop-group-last">Picked last time</h3>
          <div className="crop-grid" role="radiogroup" aria-labelledby="crop-group-last">
            <CropCard option={lastOption} selected={value === lastOption.value} onPick={onPick} />
          </div>
        </div>
      )}

      {CROP_GROUPS.map((group) => {
        const options = matches.filter((option) => option.group === group.key);
        if (options.length === 0) return null;
        return (
          <div key={group.key}>
            <h3 className="choices-title" id={`crop-group-${group.key}`}>{group.title}</h3>
            <div className="crop-grid" role="radiogroup" aria-labelledby={`crop-group-${group.key}`}>
              {options.map((option) => (
                <CropCard key={option.value} option={option} selected={value === option.value} onPick={onPick} />
              ))}
            </div>
          </div>
        );
      })}

      {matches.length === 0 && (
        <p className="muted" aria-live="polite">
          We don't check “{query}” yet. More crops and house plants are on the way.
        </p>
      )}

      <p className="muted small"><span className="crop-tag">Symptoms</span> These plants get the symptom (like leaf spots or rust), not a specific disease name yet.</p>

      <details>
        <summary>Not sure which plant it is?</summary>
        <ul className="tips">
          <li>Check the plant tag, seed packet or the store receipt.</li>
          <li>Long, narrow, grass-like leaves: corn, wheat, barley or oats.</li>
          <li>Jagged leaves split into small leaflets with a strong smell: tomato.</li>
          <li>Oval leaves with finely toothed edges on a tree: apple.</li>
          <li>Thick, fleshy leaves that store water: succulent, or aloe vera if they are long with small teeth on the edges. Tall, stiff, sword-shaped leaves: snake plant.</li>
          <li>Wavy leaves with dark spots and a purple underside: rattlesnake plant (calathea).</li>
          <li>Still not sure? Don't guess: a wrong plant gives a wrong result.</li>
        </ul>
      </details>
    </section>
  );
}
