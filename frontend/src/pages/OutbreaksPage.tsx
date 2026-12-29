// Local outbreaks flow: Check local outbreaks (enter postal code) -> View alerts (map + list of nearby disease reports).
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { api, ApiError } from "../api/client";
import type { Crop, OutbreakAlert, OutbreakResponse } from "../api/types";
import { OutbreakMap } from "../components/OutbreakMap";
import { PlantIcon } from "../components/PlantIcon";
import { CategoryBadge, formatDate, Notice } from "../components/ui";
import { cropLabel } from "../lib/crops";
import { loadPostalCode, storePostalCode } from "../lib/postal";
import { parsePostalCode } from "../lib/validation";

function AlertCard({ alert, highlighted, onShow }: { alert: OutbreakAlert; highlighted: boolean; onShow: () => void }) {
  const who = alert.is_sample
    ? `${alert.report_count} ${alert.report_count === 1 ? "report" : "reports"}`
    : `Reported by ${alert.report_count} ${alert.report_count === 1 ? "person" : "people"}`;
  return (
    <article className={`card alert-card alert-${alert.area}${highlighted ? " highlighted" : ""}`}>
      <div className="alert-head">
        <span className="alert-icon"><PlantIcon crop={alert.crop} size={40} /></span>
        <div className="grow">
          <strong>{alert.display_name}</strong> <CategoryBadge category={alert.category} />
          <p className="muted small">{cropLabel(alert.crop)} · {alert.postal_prefix} · {who}</p>
        </div>
        {alert.is_sample && <span className="badge badge-sample">Sample</span>}
      </div>
      <p className="small">Last reported {formatDate(alert.reported_on + "T12:00:00")}</p>
      {(alert.summary || alert.tips.length > 0) && (
        <details>
          <summary>How to protect your plants</summary>
          {alert.summary && <p>{alert.summary}</p>}
          {alert.tips.length > 0 && <ul className="tips">{alert.tips.map((tip) => <li key={tip}>{tip}</li>)}</ul>}
        </details>
      )}
      {alert.location && <button type="button" className="link-btn" onClick={onShow}>Show on map</button>}
    </article>
  );
}

export function OutbreaksPage() {
  const [postalCode, setPostalCode] = useState(loadPostalCode);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<OutbreakResponse | null>(null);
  const [cropFilter, setCropFilter] = useState<Crop | "all">("all");
  const [selected, setSelected] = useState<string | null>(null);
  const mapBox = useRef<HTMLDivElement>(null);

  async function check(raw: string) {
    const parsed = parsePostalCode(raw);
    if (!parsed.ok) return setError(parsed.message);
    setBusy(true);
    setError(null);
    try {
      setResult(await api.outbreaks(parsed.prefix));
      setCropFilter("all");
      setSelected(null);
      storePostalCode(parsed.prefix);
    } catch (e) {
      setResult(null);
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  // Returning visitors see their area straight away.
  useEffect(() => {
    const remembered = loadPostalCode();
    if (remembered) check(remembered);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    check(postalCode);
  }

  const crops = result ? [...new Set(result.alerts.map((a) => a.crop))] : [];
  // Memoised so the map only redraws when the results or the filter change.
  const shown = useMemo(
    () => (result ? result.alerts.filter((a) => cropFilter === "all" || a.crop === cropFilter) : []),
    [result, cropFilter],
  );
  const yours = shown.filter((a) => a.area === "yours");
  const nearby = shown.filter((a) => a.area === "nearby");
  const hasMap = !!result && (!!result.center || shown.some((a) => a.location));

  function showOnMap(prefix: string) {
    setSelected(prefix);
    mapBox.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  return (
    <>
      <h1>Local outbreaks</h1>
      <form className="card form" onSubmit={submit} noValidate>
        <label htmlFor="postal">Your postal code</label>
        <div className="inline-form">
          <input id="postal" value={postalCode} maxLength={7} autoComplete="postal-code" autoCapitalize="characters"
            placeholder="L1H 7K4" onChange={(e) => { setPostalCode(e.target.value); setError(null); }}
            aria-invalid={!!error} aria-describedby="postal-help" />
          <button className="btn btn-primary" disabled={busy}>{busy ? "Checking…" : "Check"}</button>
        </div>
        <p id="postal-help" className={error ? "field-error" : "muted small"}>
          {error ?? "We only use the first three characters, so your exact address stays private."}
        </p>
      </form>

      {result && (
        <section className="stack" aria-live="polite">
          <div className="outbreak-summary">
            <div><strong>{yours.length}</strong><span>in {result.postal_prefix}</span></div>
            <div><strong>{nearby.length}</strong><span>nearby</span></div>
            <div><strong>{result.window_days}</strong><span>days covered</span></div>
          </div>

          {result.is_sample_data && <Notice kind="warning">Some alerts are samples for development, not real reports. They are marked “Sample”.</Notice>}

          {crops.length > 1 && (
            <div className="filter-chips" role="group" aria-label="Filter by plant">
              <button type="button" aria-pressed={cropFilter === "all"} onClick={() => setCropFilter("all")}>All plants</button>
              {crops.map((crop) => (
                <button key={crop} type="button" aria-pressed={cropFilter === crop} onClick={() => setCropFilter(crop)}>
                  <PlantIcon crop={crop} size={20} /> {cropLabel(crop)}
                </button>
              ))}
            </div>
          )}

          {hasMap ? (
            <div ref={mapBox} className="card map-card">
              <OutbreakMap center={result.center} alerts={shown} selected={selected} onSelect={setSelected} />
              <div className="map-legend small">
                <span><i className="dot-key key-yours" /> Your area</span>
                <span><i className="dot-key key-nearby" /> Nearby</span>
                <span><i className="dot-key key-sample" /> Sample</span>
                <span className="muted">Bigger circle = more reports</span>
              </div>
            </div>
          ) : (
            <p className="muted small">The map isn't available for this postal area yet. The list below still covers it.</p>
          )}

          {shown.length === 0 && <Notice kind="success">No disease reports in or near {result.postal_prefix} right now.</Notice>}

          {yours.length > 0 && (
            <div className="stack">
              <h2>In your area ({result.postal_prefix})</h2>
              {yours.map((alert) => (
                <AlertCard key={alert.id} alert={alert} highlighted={selected === alert.postal_prefix} onShow={() => showOnMap(alert.postal_prefix)} />
              ))}
            </div>
          )}
          {nearby.length > 0 && (
            <div className="stack">
              <h2>Nearby</h2>
              {nearby.map((alert) => (
                <AlertCard key={alert.id} alert={alert} highlighted={selected === alert.postal_prefix} onShow={() => showOnMap(alert.postal_prefix)} />
              ))}
            </div>
          )}
          <p className="muted small center">
            Alerts come from people who chose to share a result. One is suggested once at least 5 people report the
            same problem in the same area within {result.window_days} days, and it appears after an administrator checks it.
          </p>
        </section>
      )}
    </>
  );
}
