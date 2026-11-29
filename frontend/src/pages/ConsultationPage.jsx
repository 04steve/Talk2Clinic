import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, STATUS_LABEL } from "../api.js";
import { useApp } from "../App.jsx";
import CaptureStep from "../components/CaptureStep.jsx";
import TranscriptStep from "../components/TranscriptStep.jsx";
import NoteReview from "../components/NoteReview.jsx";
import { FollowUpForm } from "./FollowUps.jsx";

const STEPS = [
  ["created", "1. Capture"],
  ["transcribed", "2. Transcript"],
  ["drafted", "3. Review draft"],
  ["approved", "4. Approved"],
];

export default function ConsultationPage() {
  const { id } = useParams();
  const { actor } = useApp();
  const [c, setC] = useState(null);
  const [error, setError] = useState("");
  const [audit, setAudit] = useState(null);
  const [showFU, setShowFU] = useState(false);
  const [fuSaved, setFuSaved] = useState(false);

  useEffect(() => {
    api.get(`/consultations/${id}`).then(setC).catch((e) => setError(e.message));
  }, [id]);

  async function showAudit() {
    setAudit(audit ? null : await api.get(`/consultations/${id}/audit`));
  }

  if (error && !c) return <div className="error">{error}</div>;
  if (!c) return <p>Loading...</p>;

  const stepIdx = STEPS.findIndex(([s]) => s === c.status);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>
            Consultation: <Link to={`/patients/${c.patient_id}`}>{c.patient_name}</Link>{" "}
            <span className="muted">{c.patient_mrn}</span>
          </h1>
          <div className="muted">
            {c.created_at.replace("T", " ")} · {c.clinician} · Language: {c.language} · Consent confirmed
          </div>
        </div>
        <span className={`pill s-${c.status}`}>{STATUS_LABEL[c.status]}</span>
      </div>

      {c.patient.allergies.length > 0 && (
        <div className="allergy-bar">⚠ Recorded allergies: {c.patient.allergies.join(", ")}</div>
      )}

      <ol className="stepper">
        {STEPS.map(([s, label], i) => (
          <li key={s} className={i < stepIdx ? "done" : i === stepIdx ? "current" : ""}>{label}</li>
        ))}
      </ol>

      {c.status === "created" && <CaptureStep c={c} onUpdate={setC} actor={actor} />}
      {c.status === "transcribed" && <TranscriptStep c={c} onUpdate={setC} actor={actor} />}
      {(c.status === "drafted" || c.status === "approved") && <NoteReview c={c} onUpdate={setC} actor={actor} />}

      {c.status === "approved" && (
        <div className="mt2">
          {fuSaved ? (
            <div className="notice">✔ Follow-up action saved. It now appears in the <Link to="/followups">follow-up queue</Link>.</div>
          ) : showFU ? (
            <FollowUpForm actor={actor} patientId={c.patient_id} sourceType="consultation" sourceId={c.id}
                          onCreated={() => { setShowFU(false); setFuSaved(true); }} />
          ) : (
            <button className="btn" onClick={() => setShowFU(true)}>+ Schedule a follow-up action for this patient</button>
          )}
        </div>
      )}

      <div className="audit">
        <button className="btn small ghost" onClick={showAudit}>{audit ? "Hide" : "Show"} audit trail</button>
        {audit && (
          <ul>
            {audit.map((a, i) => (
              <li key={i}><code>{a.at.replace("T", " ")}</code> {a.actor}: {a.action.replaceAll("_", " ")} {a.detail && <span className="muted">({a.detail})</span>}</li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
