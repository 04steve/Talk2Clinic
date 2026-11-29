import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";

const SOAP = [
  ["S", "Subjective", [
    ["chief_complaint", "Chief complaint"],
    ["history_of_presenting_illness", "History of presenting illness"],
    ["past_medical_history", "Past medical history"],
    ["medications", "Current medications"],
    ["allergies", "Allergies (as discussed)"],
    ["family_social_history", "Family / social history"],
  ]],
  ["O", "Objective", [
    ["vital_signs", "Vital signs"],
    ["examination_findings", "Examination findings"],
  ]],
  ["A", "Assessment (clinician's own words only)", [
    ["clinician_assessment", "Clinician assessment"],
  ]],
  ["P", "Plan", [
    ["plan", "Management plan"],
    ["investigations_ordered", "Investigations ordered"],
  ]],
];

const VERIFY_BADGE = {
  verified: ["✓ In transcript", "v-ok"],
  approximate: ["≈ Close match", "v-approx"],
  not_found: ["✗ Not found in transcript", "v-bad"],
};

const clone = (o) => JSON.parse(JSON.stringify(o));

export default function NoteReview({ c, onUpdate, actor }) {
  const { health } = useApp();
  const latest = c.note_versions[c.note_versions.length - 1];
  const readOnly = c.status === "approved";
  const [note, setNote] = useState(() => clone(latest.content));
  const [dirty, setDirty] = useState(false);
  const [quote, setQuote] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [viewVersion, setViewVersion] = useState(null);

  useEffect(() => {
    setNote(clone(latest.content));
    setDirty(false);
  }, [latest.id]);

  const shown = viewVersion ? viewVersion.content : note;
  const editable = !readOnly && !viewVersion;

  const blocking = useMemo(
    () => Object.values(note.sections).flat().filter(
      (it) => it.origin === "ai" && it.verification === "not_found" && !it.clinician_confirmed
    ).length,
    [note]
  );

  function mutate(fn) {
    const n = clone(note);
    fn(n);
    setNote(n);
    setDirty(true);
  }

  async function run(label, fn) {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  const save = () => run("save", async () => {
    onUpdate(await api.put(`/consultations/${c.id}/note`, { content: note, actor }));
  });

  const approve = () => {
    if (!window.confirm(`I, ${actor}, have reviewed this note against the transcript and approve it as the official clinical record.`)) return;
    run("approve", async () => {
      if (dirty) await api.put(`/consultations/${c.id}/note`, { content: note, actor });
      onUpdate(await api.post(`/consultations/${c.id}/approve`, { actor }));
    });
  };

  const regenerate = () => {
    if (dirty && !window.confirm("Regenerating will discard your unsaved edits. Continue?")) return;
    run("regen", async () => onUpdate(await api.post(`/consultations/${c.id}/draft`, { actor })));
  };

  const reject = () => {
    const reason = window.prompt("Reason for rejecting this draft (kept in the audit trail):");
    if (reason === null) return;
    run("reject", async () => onUpdate(await api.post(`/consultations/${c.id}/reject`, { actor, reason })));
  };

  return (
    <div className="review">
      <div className="review-note">
        <div className={readOnly ? "banner approved" : "banner ai"}>
          {readOnly ? `✔ APPROVED BY ${c.approved_by?.toUpperCase()} · ${c.approved_at?.replace("T", " ")}` : "AI GENERATED — AWAITING CLINICIAN REVIEW"}
        </div>
        {viewVersion && (
          <div className="notice">
            Viewing version {viewVersion.version} ({viewVersion.kind.replace("_", " ")}) read-only.{" "}
            <button className="btn small" onClick={() => setViewVersion(null)}>Back to current</button>
          </div>
        )}
        {error && <div className="error">{error}</div>}

        {!readOnly && <Alerts note={shown} onQuote={setQuote} />}

        {SOAP.map(([letter, title, sections]) => (
          <section key={letter} className="soap">
            <h3><span className="soap-letter">{letter}</span> {title}</h3>
            {sections.map(([key, label]) => (
              <Section
                key={key}
                label={label}
                items={shown.sections[key] || []}
                editable={editable}
                onQuote={setQuote}
                onEdit={(i, text) => mutate((n) => { n.sections[key][i].text = text; n.sections[key][i].edited = true; })}
                onDelete={(i) => mutate((n) => { n.sections[key].splice(i, 1); })}
                onConfirm={(i) => mutate((n) => { n.sections[key][i].clinician_confirmed = true; })}
                onAdd={() => mutate((n) => { (n.sections[key] ||= []).push({ text: "", source_quote: "", speaker: "clinician", origin: "clinician" }); })}
              />
            ))}
          </section>
        ))}

        {editable && (
          <div className="actions">
            <button className="btn" disabled={!dirty || !!busy} onClick={save}>{busy === "save" ? "Saving..." : "Save edits"}</button>
            <button className="btn" disabled={!!busy || !health?.claude} onClick={regenerate}>{busy === "regen" ? "Regenerating..." : "Regenerate draft"}</button>
            <button className="btn danger" disabled={!!busy} onClick={reject}>Reject draft</button>
            <button className="btn primary" disabled={!!busy || blocking > 0} onClick={approve}>
              {busy === "approve" ? "Approving..." : "Approve & save to record"}
            </button>
            {blocking > 0 && <span className="muted">{blocking} unsupported item(s) must be edited, confirmed or deleted first.</span>}
          </div>
        )}

        <details className="versions">
          <summary>Version history ({c.note_versions.length})</summary>
          <ul>
            {c.note_versions.map((v) => (
              <li key={v.id}>
                <button className="link" onClick={() => setViewVersion(v.id === latest.id && !readOnly ? null : v)}>
                  v{v.version} · {v.kind.replace("_", " ")} · {v.author} · {v.created_at.replace("T", " ")}
                </button>
              </li>
            ))}
          </ul>
          <p className="muted">Model: {shown.model} · generated {shown.generated_at?.replace("T", " ")}</p>
        </details>
      </div>

      <TranscriptPanel text={c.transcript_edited ?? c.transcript_original ?? ""} quote={quote} />
    </div>
  );
}

function Section({ label, items, editable, onQuote, onEdit, onDelete, onConfirm, onAdd }) {
  return (
    <div className="section">
      <div className="section-head">
        <h4>{label}</h4>
        {editable && <button className="btn small ghost" onClick={onAdd}>+ Add</button>}
      </div>
      {items.length === 0 && <div className="empty">Not discussed</div>}
      {items.map((it, i) => {
        const [badge, cls] = it.origin === "clinician" ? ["Added by clinician", "v-clin"] : VERIFY_BADGE[it.verification] || ["", ""];
        return (
          <div key={i} className={`item ${it.verification === "not_found" && !it.clinician_confirmed ? "item-bad" : ""}`}>
            {editable ? (
              <input className="item-text" value={it.text} placeholder="Type a note item..." onChange={(e) => onEdit(i, e.target.value)} />
            ) : (
              <div className="item-text ro">{it.text}</div>
            )}
            <div className="item-meta">
              <span className={`badge ${cls}`}>{badge}</span>
              {it.speaker && it.origin !== "clinician" && <span className={`badge sp-${it.speaker}`}>{it.speaker === "patient" ? "Patient reported" : it.speaker === "clinician" ? "Clinician stated" : "Speaker unclear"}</span>}
              {it.edited && <span className="badge v-clin">Edited</span>}
              {it.clinician_confirmed && <span className="badge v-clin">Confirmed by clinician</span>}
              {it.source_quote && (
                <button className="quote" onClick={() => onQuote(it.source_quote)} title="Show in transcript">
                  "{it.source_quote}"
                </button>
              )}
              {editable && (
                <span className="item-actions">
                  {it.verification === "not_found" && !it.clinician_confirmed && (
                    <button className="btn small" onClick={() => onConfirm(i)}>I confirm this was said</button>
                  )}
                  <button className="btn small ghost" onClick={() => onDelete(i)}>Delete</button>
                </span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

const SEV_ORDER = { high: 0, medium: 1, info: 2 };

function Alerts({ note, onQuote }) {
  const rules = [...(note.rule_alerts || [])].sort((a, b) => SEV_ORDER[a.severity] - SEV_ORDER[b.severity]);
  const ai = note.ai_safety_prompts || [];
  const contra = note.contradictions || [];
  const missing = note.missing_information || [];
  if (!rules.length && !ai.length && !contra.length && !missing.length) return null;

  return (
    <div className="alerts">
      <h3>Review prompts <span className="muted">(prompts for professional review, not diagnoses)</span></h3>
      {rules.map((a, i) => (
        <div key={`r${i}`} className={`alert sev-${a.severity}`}>
          <div>{a.message}</div>
          <div className="alert-src">
            Source: {a.source}
            {a.source_quote && <> · <button className="quote" onClick={() => onQuote(a.source_quote)}>"{a.source_quote}"</button></>}
          </div>
        </div>
      ))}
      {ai.map((a, i) => (
        <div key={`a${i}`} className="alert sev-medium">
          <div>{a.prompt}</div>
          <div className="alert-src">Source: AI review of transcript · <button className="quote" onClick={() => onQuote(a.source_quote)}>"{a.source_quote}"</button></div>
        </div>
      ))}
      {contra.map((ct, i) => (
        <div key={`c${i}`} className="alert sev-medium">
          <div><b>Possible contradiction:</b> {ct.description}</div>
          <div className="alert-src">
            {ct.source_quotes.map((q, j) => <button key={j} className="quote" onClick={() => onQuote(q)}>"{q}"</button>)}
          </div>
        </div>
      ))}
      {missing.length > 0 && (
        <div className="alert sev-info">
          <b>Not covered in the consultation:</b>
          <ul>{missing.map((m, i) => <li key={i}>{m}</li>)}</ul>
        </div>
      )}
    </div>
  );
}

function findQuote(text, quote) {
  if (!quote) return null;
  const q = quote.trim();
  let idx = text.toLowerCase().indexOf(q.toLowerCase());
  if (idx >= 0) return [idx, idx + q.length];
  // Tolerate punctuation / whitespace differences.
  const words = q.split(/\W+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return null;
  const m = new RegExp(words.join("\\W+"), "i").exec(text);
  return m ? [m.index, m.index + m[0].length] : null;
}

function TranscriptPanel({ text, quote }) {
  const markRef = useRef(null);
  const span = findQuote(text, quote);

  useEffect(() => {
    markRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [quote]);

  return (
    <aside className="transcript-panel">
      <h3>Transcript</h3>
      <p className="muted small">Click any quote in the note to find it here.</p>
      {quote && !span && <div className="error small">This quote could not be found in the transcript.</div>}
      <div className="transcript-text">
        {span ? (
          <>
            {text.slice(0, span[0])}
            <mark ref={markRef}>{text.slice(span[0], span[1])}</mark>
            {text.slice(span[1])}
          </>
        ) : text}
      </div>
    </aside>
  );
}
