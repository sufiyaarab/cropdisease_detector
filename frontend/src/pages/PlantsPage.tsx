// My Plants flow, step 1: the garden. Saved plants grow in planters the owner picks, in a garden they
// can theme and decorate. Tap a plant to open its page. A plain list view is one tap away.
import { useEffect, useRef, useState, type PointerEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Decoration, Garden, GardenSettings, Planter, PlantSummary } from "../api/types";
import { DECORATIONS, GardenScene, GROUNDS, THEMES } from "../components/garden/GardenScene";
import { PlanterArt, PLANTERS } from "../components/garden/Planter";
import { PlantIcon } from "../components/PlantIcon";
import { CategoryBadge, formatDate, LoadState, Notice } from "../components/ui";
import { cropLabel } from "../lib/crops";
import { healthText, moved } from "../lib/garden";
import { useLoad } from "../lib/useLoad";

type View = "garden" | "list";
const VIEW_KEY = "cdm.plantsView";

function loadView(): View {
  try {
    return localStorage.getItem(VIEW_KEY) === "list" ? "list" : "garden";
  } catch {
    return "garden";
  }
}

export function PlantsPage() {
  const { data, error, loading, retry } = useLoad(() => api.getGarden(), []);
  const [garden, setGarden] = useState<Garden | null>(null);
  const [view, setView] = useState<View>(loadView);
  const [editing, setEditing] = useState(false);
  const [potFor, setPotFor] = useState<string | null>(null);
  const [dragId, setDragId] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const saveTimer = useRef<number | undefined>(undefined);
  const dragStart = useRef<string[]>([]);

  useEffect(() => { if (data) setGarden(data); }, [data]);
  useEffect(() => () => window.clearTimeout(saveTimer.current), []);

  function chooseView(next: View) {
    setView(next);
    setEditing(false);
    try { localStorage.setItem(VIEW_KEY, next); } catch { /* private browsing */ }
  }

  function failed(e: unknown) {
    setSaveError(e instanceof ApiError ? e.message : "Your change wasn't saved. Check your connection and try again.");
  }

  // Look of the garden: shown straight away, saved shortly after the last change.
  function changeSettings(changes: Partial<GardenSettings>) {
    if (!garden) return;
    const settings = { ...garden.settings, ...changes };
    setGarden({ ...garden, settings });
    setSaveError(null);
    window.clearTimeout(saveTimer.current);
    saveTimer.current = window.setTimeout(() => { api.saveGardenSettings(settings).catch(failed); }, 500);
  }

  function toggleDecoration(d: Decoration) {
    if (!garden) return;
    const has = garden.settings.decorations.includes(d);
    changeSettings({ decorations: has ? garden.settings.decorations.filter((x) => x !== d) : [...garden.settings.decorations, d] });
  }

  async function saveOrder(plants: PlantSummary[]) {
    setSaveError(null);
    try {
      const saved = await api.saveGardenLayout(plants.map((p) => p.id));
      setGarden((g) => (g ? { ...g, plants: saved.plants } : g));
    } catch (e) {
      failed(e);
    }
  }

  function move(id: string, to: number) {
    if (!garden) return;
    const plants = moved(garden.plants, id, to);
    if (plants === garden.plants) return;
    setGarden({ ...garden, plants });
    saveOrder(plants);
  }

  async function changePlanter(plant: PlantSummary, planter: Planter) {
    if (!garden) return;
    setGarden({ ...garden, plants: garden.plants.map((p) => (p.id === plant.id ? { ...p, planter } : p)) });
    setSaveError(null);
    try {
      await api.updatePlant(plant.id, { planter });
    } catch (e) {
      failed(e);
    }
  }

  // Drag to arrange (mouse, touch and pen). Arrow buttons do the same for keyboard users.
  function onPointerDown(e: PointerEvent<HTMLLIElement>, id: string) {
    if (!editing || e.button !== 0 || (e.target as HTMLElement).closest("button") || !garden) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragStart.current = garden.plants.map((p) => p.id);
    setDragId(id);
  }

  function onPointerMove(e: PointerEvent<HTMLLIElement>) {
    if (!dragId || !garden) return;
    const over = document.elementFromPoint(e.clientX, e.clientY)?.closest<HTMLElement>("[data-plot-id]");
    const overId = over?.dataset.plotId;
    if (overId && overId !== dragId) {
      setGarden({ ...garden, plants: moved(garden.plants, dragId, garden.plants.findIndex((p) => p.id === overId)) });
    }
  }

  function onPointerUp() {
    if (!dragId || !garden) return;
    setDragId(null);
    if (garden.plants.map((p) => p.id).join() !== dragStart.current.join()) saveOrder(garden.plants);
  }

  if (!garden) {
    return (
      <>
        <h1>My plants</h1>
        <LoadState loading={loading} error={error} retry={retry} />
      </>
    );
  }

  const { settings, plants } = garden;
  const due = plants.filter((p) => p.needs_update).length;
  const potPlant = plants.find((p) => p.id === potFor) ?? null;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>My plants</h1>
          {plants.length > 0 && (
            <p className="muted small">
              {plants.length} {plants.length === 1 ? "plant" : "plants"}
              {due > 0 && <>, {due} {due === 1 ? "needs" : "need"} a new photo</>}
            </p>
          )}
        </div>
        {plants.length > 0 && (
          <div className="segmented compact" role="group" aria-label="Show plants as">
            <button type="button" aria-pressed={view === "garden"} onClick={() => chooseView("garden")}>Garden</button>
            <button type="button" aria-pressed={view === "list"} onClick={() => chooseView("list")}>List</button>
          </div>
        )}
      </div>

      {saveError && <Notice kind="error">{saveError}</Notice>}

      {view === "garden" || plants.length === 0 ? (
        <GardenScene theme={settings.theme} ground={settings.ground} decorations={settings.decorations}
          name={settings.name}
          toolbar={(
            <button type="button" aria-pressed={editing} onClick={() => { setEditing(!editing); setPotFor(null); }}>
              {editing ? "Done" : "Customize"}
            </button>
          )}>
          <div className={editing ? "arranging-wrap" : undefined}>
            {plants.length === 0 ? (
              <div className="garden-empty">
                <p><strong>Your garden is empty.</strong></p>
                <p>Scan a plant, then choose “Save to My plants” on the result to plant it here.</p>
                <Link className="btn btn-primary" to="/scan">Scan a plant</Link>
              </div>
            ) : (
              <ul className="plots" aria-label="Plants in your garden">
                {plants.map((plant, index) => {
                  const art = (
                    <>
                      {plant.needs_update && <span className="needs-photo" title="No new photo in a while">Photo due</span>}
                      <span className="plot-art">
                        <PlantIcon crop={plant.crop} size={64} bare />
                        <PlanterArt kind={plant.planter} width={86} />
                      </span>
                      <span className="stake">
                        <strong>{plant.name}</strong>
                        <span className={`plot-health ${plant.health}`} title={healthText(plant)}><span className="ellipsis">{healthText(plant)}</span></span>
                      </span>
                    </>
                  );
                  return (
                    <li key={plant.id} data-plot-id={plant.id}
                      className={`plot ${plant.planter}${dragId === plant.id ? " dragging" : ""}`}
                      onPointerDown={(e) => onPointerDown(e, plant.id)} onPointerMove={onPointerMove}
                      onPointerUp={onPointerUp} onPointerCancel={onPointerUp}>
                      {editing ? (
                        <>
                          {art}
                          <span className="plot-tools">
                            <button type="button" disabled={index === 0} onClick={() => move(plant.id, index - 1)}
                              aria-label={`Move ${plant.name} earlier`}>‹</button>
                            <button type="button" onClick={() => setPotFor(plant.id)}
                              aria-label={`Change ${plant.name}'s planter`}>Pot</button>
                            <button type="button" disabled={index === plants.length - 1}
                              onClick={() => move(plant.id, index + 1)} aria-label={`Move ${plant.name} later`}>›</button>
                          </span>
                        </>
                      ) : (
                        <Link to={`/plants/${plant.id}`} className="plot-link"
                          aria-label={`${plant.name}, ${cropLabel(plant.crop)}: ${healthText(plant)}${plant.needs_update ? ", photo due" : ""}`}>
                          {art}
                        </Link>
                      )}
                    </li>
                  );
                })}
                {!editing && (
                  <li className="plot-add-wrap">
                    <Link to="/scan" className="plot-add"><span aria-hidden="true">+</span><span>Add a plant</span></Link>
                  </li>
                )}
              </ul>
            )}
          </div>
        </GardenScene>
      ) : (
        <ul className="stack plain-list" aria-label="Your plants">
          {plants.map((plant) => (
            <li key={plant.id}>
              <Link to={`/plants/${plant.id}`} className="card plant-row">
                <span className="plant-row-icon"><PlantIcon crop={plant.crop} size={40} /></span>
                <span className="grow">
                  <strong>{plant.name}</strong>
                  <span className="muted small">{cropLabel(plant.crop)}, {plant.scan_count} {plant.scan_count === 1 ? "photo check" : "photo checks"}</span>
                  <span className="small" style={{ display: "block" }}>
                    {plant.latest ? <>{plant.latest.display_name} <CategoryBadge category={plant.latest.category} /></> : healthText(plant)}
                  </span>
                  <span className="muted small">Last updated {formatDate(plant.last_update_at)}</span>
                </span>
                {plant.needs_update && <span className="badge badge-due">Photo due</span>}
              </Link>
            </li>
          ))}
        </ul>
      )}

      {editing && potPlant && (
        <section className="card garden-panel" aria-label={`Planter for ${potPlant.name}`}>
          <h2>Planter for {potPlant.name}</h2>
          <div className="planter-picker">
            {PLANTERS.map((p) => (
              <button key={p.value} type="button" aria-pressed={potPlant.planter === p.value}
                onClick={() => changePlanter(potPlant, p.value)}>
                <PlanterArt kind={p.value} width={64} />
                {p.label}
              </button>
            ))}
          </div>
          <button type="button" className="btn btn-secondary" onClick={() => setPotFor(null)}>Close</button>
        </section>
      )}

      {editing && (
        <section className="card garden-panel" aria-label="Customize your garden">
          <p className="muted small">Drag plants to rearrange them, or use the arrows. Tap “Pot” to change a planter.</p>
          <fieldset>
            <label htmlFor="garden-name"><strong>Garden name</strong></label>
            <input id="garden-name" value={settings.name} maxLength={40} placeholder="My garden"
              onChange={(e) => changeSettings({ name: e.target.value })} />
          </fieldset>
          <fieldset>
            <legend>Theme</legend>
            <div className="swatches">
              {THEMES.map((t) => (
                <button key={t.value} type="button" className="swatch" aria-pressed={settings.theme === t.value}
                  onClick={() => changeSettings({ theme: t.value })}>
                  <span className={`chip theme-${t.value}`} aria-hidden="true" /><span>{t.label}</span>
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend>Ground</legend>
            <div className="swatches grounds">
              {GROUNDS.map((g) => (
                <button key={g.value} type="button" className="swatch" aria-pressed={settings.ground === g.value}
                  onClick={() => changeSettings({ ground: g.value })}>
                  <span className={`chip ground-${g.value}`} aria-hidden="true" /><span>{g.label}</span>
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend>Decorations</legend>
            <div className="toggle-chips">
              {DECORATIONS.map((d) => (
                <button key={d.value} type="button" aria-pressed={settings.decorations.includes(d.value)}
                  onClick={() => toggleDecoration(d.value)}>{d.label}</button>
              ))}
            </div>
          </fieldset>
          <button type="button" className="btn btn-primary" onClick={() => { setEditing(false); setPotFor(null); }}>Done</button>
        </section>
      )}

      {plants.length > 0 && !editing && (
        <p className="muted small">
          “Photo due” means a plant hasn't had a new photo check for {garden.reminder_interval_days} days. We'll remind
          you with the bell at the top and by email.
        </p>
      )}
    </>
  );
}
