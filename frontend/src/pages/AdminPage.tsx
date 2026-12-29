// Administrator page: requests for unsupported plants (ER-13), the treatment table
// with its legal and suitability checks (ER-05, CR-10, E6), and area alerts waiting
// for review (ER-11, E14). The backend refuses every call from a non-admin account.
import { useState } from "react";
import { api, ApiError } from "../api/client";
import type { AlertReview, TreatmentEntryCheck } from "../api/types";
import { formatDate, LoadState, Notice } from "../components/ui";
import { cropLabel } from "../lib/crops";
import { useLoad } from "../lib/useLoad";

export function AdminPage() {
  return (
    <>
      <h1>Admin</h1>
      <RequestsSection />
      <AlertsSection />
      <TreatmentsSection />
    </>
  );
}

function RequestsSection() {
  const { data, ...state } = useLoad(() => api.adminRequests(), []);
  return (
    <section className="card">
      <h2>Requested plants and problems</h2>
      {!data ? <LoadState {...state} /> : data.rows.length === 0 ? (
        <p className="muted">No requests yet. They appear here when someone asks for a plant we don't support.</p>
      ) : (
        <div className="table-scroll">
          <table className="admin-table">
            <thead><tr><th>Name</th><th>Type</th><th className="num">People</th><th className="num">Requests</th><th>Last asked</th></tr></thead>
            <tbody>
              {data.rows.map((r) => (
                <tr key={`${r.kind}-${r.name}`}>
                  <td>{r.name}</td><td>{r.kind === "crop" ? "Plant" : "Problem"}</td>
                  <td className="num">{r.users}</td><td className="num">{r.requests}</td><td>{formatDate(r.last_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function AlertsSection() {
  const { data, retry: reload, ...state } = useLoad(() => api.adminAlerts(), []);
  const [error, setError] = useState<string | null>(null);

  async function decide(alert: AlertReview, decision: "approve" | "dismiss") {
    setError(null);
    try {
      await api.adminDecideAlert(alert.id, decision);
      reload();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    }
  }

  return (
    <section className="card">
      <h2>Area alerts to review</h2>
      <p className="muted small">An alert is proposed when 5 or more different gardeners share the same problem in the same postal area within 14 days. Nobody sees it until you approve it.</p>
      {error && <Notice kind="error">{error}</Notice>}
      {!data ? <LoadState retry={reload} {...state} /> : data.length === 0 ? <p className="muted">No alerts proposed.</p> : (
        <div className="stack">
          {data.map((a) => (
            <article key={a.id} className="card">
              <strong>{a.display_name}</strong>
              <p>{cropLabel(a.crop)} · {a.postal_prefix} · {a.users} gardeners · {formatDate(a.first_report + "T12:00:00")} to {formatDate(a.last_report + "T12:00:00")}</p>
              {a.status === "pending" ? (
                <div className="row-actions">
                  <button className="btn btn-primary" onClick={() => decide(a, "approve")}>Approve and show</button>
                  <button className="btn btn-secondary" onClick={() => decide(a, "dismiss")}>Dismiss</button>
                </div>
              ) : <p className="muted small">{a.status === "approved" ? "Approved: shown on Local outbreaks" : "Dismissed"}</p>}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

function TreatmentsSection() {
  const { data, retry: reload, ...state } = useLoad(() => api.adminTreatments(), []);
  const [editing, setEditing] = useState<string | null>(null);
  if (!data) return <section className="card"><h2>Treatment table</h2><LoadState retry={reload} {...state} /></section>;
  return (
    <section className="card">
      <h2>Treatment table</h2>
      <p>
        {data.steps_passing} of {data.steps_total} steps pass both checks ({Math.round(data.pass_rate * 100)}%).
        {" "}{data.labels_with_plan} of {data.labels_total} labels have a care plan.
      </p>
      <p className="muted small">
        Allowable List version set on the server: {data.allowable_list_version || "none (products can't pass yet)"}.
        A product is never shown unless both checks pass. Practices without a review show only as drafts in development.
      </p>
      <div className="stack">
        {data.entries.map((e) => (
          <details key={e.label} open={editing === e.label}>
            <summary>
              {e.label} · v{e.version} · <span className={e.passing === e.total ? "pass" : "fail"}>{e.passing}/{e.total} pass</span>
            </summary>
            <StepList entry={e} />
            {editing === e.label
              ? <EntryEditor label={e.label} onDone={() => { setEditing(null); reload(); }} />
              : <button className="btn btn-secondary" onClick={() => setEditing(e.label)}>Edit entry</button>}
          </details>
        ))}
      </div>
    </section>
  );
}

function StepList({ entry }: { entry: TreatmentEntryCheck }) {
  return (
    <ul className="tips">
      {entry.steps.map((s, i) => (
        <li key={i}>
          <strong>{s.title}</strong> ({s.kind}): legal <span className={s.legal_ok ? "pass" : "fail"}>{s.legal_ok ? "pass" : "fail"}</span>,
          {" "}suitability <span className={s.suitable_ok ? "pass" : "fail"}>{s.suitable_ok ? "pass" : "fail"}</span>
          {s.problems.length > 0 && <span className="muted small"> · {s.problems.join("; ")}</span>}
        </li>
      ))}
    </ul>
  );
}

/** Edits one entry as JSON. Each save creates a new version in the change log (who and when). */
function EntryEditor({ label, onDone }: { label: string; onDone: () => void }) {
  const { data, ...state } = useLoad(() => api.adminGetTreatment(label), [label]);
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (!data) return <LoadState {...state} />;
  const value = text ?? JSON.stringify(data, null, 2);

  async function save() {
    setError(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(value);
    } catch {
      return setError("That isn't valid JSON. Check for a missing comma or quote.");
    }
    setBusy(true);
    try {
      await api.adminUpdateTreatment(label, parsed);
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="form">
      <label htmlFor={`edit-${label}`}>Entry for {label}</label>
      <textarea id={`edit-${label}`} className="json-edit" value={value} onChange={(e) => setText(e.target.value)} spellCheck={false} />
      <p className="muted small">For a product, set legal_basis to "allowable_list" with the list version, or "o_reg_63_09_exception" with the exception. Every step needs suitability_source, reviewed_by and reviewed_on (YYYY-MM-DD) to pass.</p>
      {error && <Notice kind="error">{error}</Notice>}
      <div className="row-actions">
        <button className="btn btn-primary" disabled={busy} onClick={save}>{busy ? "Saving…" : "Save new version"}</button>
        <button className="btn btn-secondary" onClick={onDone}>Cancel</button>
      </div>
    </div>
  );
}
