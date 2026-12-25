// Disease detection flow, steps 4 and 5: Results (diagnosis + confidence) -> Care plan -> Save plant.
// Also: share the result with local outbreak alerts (opt-in, signed-in accounts only).
import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { ScanResult } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ExamplesCard, SeverityCard, SpotPhoto, StageStrip } from "../components/DiseaseVisuals";
import { CarePlanCard, CategoryBadge, ConfidenceBar, LoadState, Notice, ScanPhoto, Stepper } from "../components/ui";
import { useLoad } from "../lib/useLoad";
import { loadPostalCode, storePostalCode } from "../lib/postal";
import { parsePostalCode, validatePlantName } from "../lib/validation";

function SavePlant({ scan }: { scan: ScanResult }) {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const check = validatePlantName(name);
    if (!check.ok) return setError(check.message);
    setBusy(true);
    try {
      const plant = await api.savePlant(name.trim(), scan.id);
      navigate(`/plants/${plant.id}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not save. Please try again.");
      setBusy(false);
    }
  }

  return (
    <form className="card form" onSubmit={submit} noValidate>
      <h2>Save this plant</h2>
      <p className="muted">Keep this result and add new photos later to track how the plant is doing.</p>
      <label htmlFor="plant-name">Plant name</label>
      <input id="plant-name" value={name} maxLength={60} placeholder="For example: Balcony tomato"
        onChange={(e) => { setName(e.target.value); setError(null); }}
        aria-invalid={!!error} aria-describedby="plant-name-error" />
      <p id="plant-name-error" className="field-error">{error ?? ""}</p>
      <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save to My plants"}</button>
    </form>
  );
}

/** Guests can see results but need an account to save. Signing up keeps this scan. */
function GuestSave() {
  const location = useLocation();
  return (
    <section className="card">
      <h2>Want to keep this plant?</h2>
      <p className="muted">
        Create a free account to save this result and add new photos later to see how the plant is doing.
        This scan comes with you.
      </p>
      <div className="row">
        <Link className="btn btn-primary" to="/login" state={{ from: location.pathname, mode: "signup" }}>Create account</Link>
        <Link className="btn btn-secondary" to="/login" state={{ from: location.pathname }}>Log in</Link>
      </div>
    </section>
  );
}

/** Opt-in: add this result to local outbreak alerts. Only the first 3 postal code characters are shared. */
function ShareCard({ scan }: { scan: ScanResult }) {
  const { isGuest } = useAuth();
  const location = useLocation();
  const [postal, setPostal] = useState(loadPostalCode);
  const [shared, setShared] = useState(scan.shared_postal_prefix);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (shared) {
    return (
      <Notice kind="success">
        <p>Shared anonymously for the {shared} area. Thank you, this helps gardeners near you.</p>
        <Link to="/outbreaks">See local outbreaks</Link>
      </Notice>
    );
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const parsed = parsePostalCode(postal);
    if (!parsed.ok) return setError(parsed.message);
    setBusy(true);
    setError(null);
    try {
      const updated = await api.shareScan(scan.id, parsed.prefix);
      storePostalCode(parsed.prefix);
      setShared(updated.shared_postal_prefix);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not share. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h2>Warn gardeners near you</h2>
      <p className="muted">
        Share this result with local outbreak alerts. We only share the problem, the date and the first 3
        characters of your postal code. Never your address, name or photo.
      </p>
      {isGuest ? (
        <Link className="btn btn-secondary" to="/login" state={{ from: location.pathname }}>Log in to share</Link>
      ) : (
        <form className="form" onSubmit={submit} noValidate>
          <label htmlFor="share-postal">Your postal code</label>
          <input id="share-postal" value={postal} maxLength={7} autoComplete="postal-code" autoCapitalize="characters"
            placeholder="L1H 7K4" onChange={(e) => { setPostal(e.target.value); setError(null); }}
            aria-invalid={!!error} aria-describedby="share-postal-error" />
          <p id="share-postal-error" className="field-error">{error ?? ""}</p>
          <button className="btn btn-secondary" disabled={busy}>{busy ? "Sharing…" : "Share anonymously"}</button>
        </form>
      )}
    </section>
  );
}

export function ResultPage() {
  const { isGuest } = useAuth();
  const { id = "" } = useParams();
  const { data: scan, ...state } = useLoad(() => api.getScan(id), [id]);
  if (!scan) return <LoadState {...state} />;

  const retakeLink = scan.plant_id ? `/scan?plant=${scan.plant_id}` : "/scan";
  const others = scan.candidates.slice(1);

  return (
    <>
      <Stepper current={scan.status === "diagnosed" ? 4 : 3} />
      {scan.status === "diagnosed" && scan.severity
        ? <SpotPhoto scanId={scan.id} severity={scan.severity} attention={scan.attention}
            canExplain={scan.top?.category !== "healthy"} />
        : <ScanPhoto scanId={scan.id} alt="The photo you scanned" />}

      {scan.status === "diagnosed" && scan.top && (
        <>
          <section className="card">
            <p className="muted small">Most likely</p>
            <h1>{scan.top.display_name} <CategoryBadge category={scan.top.category} /></h1>
            <ConfidenceBar candidate={scan.top} label="Confidence" />
            {scan.changed_from && (
              <Notice kind="warning">The condition has changed since the last photo (was: {scan.changed_from}). The care plan below is updated.</Notice>
            )}
            {others.length > 0 && (
              <details>
                <summary>Other possibilities</summary>
                {others.map((c) => <ConfidenceBar key={c.label} candidate={c} />)}
              </details>
            )}
          </section>
          {scan.severity && <SeverityCard scanId={scan.id} severity={scan.severity} isHealthy={scan.top.category === "healthy"} />}
          {scan.visuals && <ExamplesCard visuals={scan.visuals} name={scan.top.display_name} />}
          {scan.visuals && scan.severity && scan.top.category !== "healthy" && <StageStrip visuals={scan.visuals} level={scan.severity.level} />}
          {scan.care_plan && <CarePlanCard plan={scan.care_plan} />}
        </>
      )}

      {scan.status === "not_sure" && (
        <section className="card">
          <h1>We are not sure</h1>
          <p>The photo did not match one problem clearly enough, so we are not giving a diagnosis or a care plan. These are the closest matches:</p>
          {scan.candidates.map((c) => <ConfidenceBar key={c.label} candidate={c} />)}
          <h2>What you can do</h2>
          <ul className="tips">
            <li>Retake the photo closer to one affected leaf, in daylight.</li>
            <li>Add a second photo of a different affected leaf.</li>
            <li>Show the leaf to a local garden centre or plant expert.</li>
          </ul>
          <Link className="btn btn-primary" to={retakeLink}>Retake photo</Link>
        </section>
      )}

      {scan.plant_id
        ? <Link className="btn btn-secondary" to={`/plants/${scan.plant_id}`}>Go to this plant's page</Link>
        : isGuest ? <GuestSave /> : <SavePlant scan={scan} />}
      {scan.status === "diagnosed" && scan.top && scan.top.category !== "healthy" && <ShareCard scan={scan} />}
      {scan.status === "diagnosed" && <Link className="link-btn center" to={retakeLink}>Scan again</Link>}
      <p className="muted small center">This is an AI estimate, not a professional diagnosis.</p>
    </>
  );
}
