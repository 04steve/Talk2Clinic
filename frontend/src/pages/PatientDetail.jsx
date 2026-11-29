import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, INV_LABEL, STATUS_LABEL } from "../api.js";
import { useApp } from "../App.jsx";
import { APPT_LABEL } from "./Appointments.jsx";
import { FollowUpForm, FollowUpTable } from "./FollowUps.jsx";
import { REF_LABEL } from "./Referrals.jsx";

export default function PatientDetail() {
  const { id } = useParams();
  const { actor } = useApp();
  const [p, setP] = useState(null);
  const [error, setError] = useState("");
  const [showFU, setShowFU] = useState(false);

  const load = () => api.get(`/patients/${id}`).then(setP).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [id]);

  async function updateFU(f, body) {
    try {
      await api.patch(`/followups/${f.id}`, { ...body, actor });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  if (error) return <div className="error">{error}</div>;
  if (!p) return <p>Loading...</p>;

  return (
    <>
      <div className="page-head">
        <h1>{p.full_name} <span className="muted">{p.mrn}</span></h1>
        <Link className="btn primary" to={`/consult/new?patient=${p.id}`}>+ New consultation</Link>
      </div>
      <PatientCard p={p} />

      <h2>Consultations</h2>
      {p.consultations.length === 0 ? <p className="muted">None yet.</p> : (
        <table className="table">
          <thead><tr><th>Date</th><th>Clinician</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {p.consultations.map((c) => (
              <tr key={c.id}>
                <td>{c.created_at.replace("T", " ")}</td>
                <td>{c.clinician}</td>
                <td><span className={`pill s-${c.status}`}>{STATUS_LABEL[c.status]}</span></td>
                <td><Link to={`/consult/${c.id}`}>Open</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Investigations</h2>
      {p.investigations.length === 0 ? <p className="muted">None.</p> : (
        <table className="table">
          <thead><tr><th>Test</th><th>Requested</th><th>Status</th><th>Result</th></tr></thead>
          <tbody>
            {p.investigations.map((i) => (
              <tr key={i.id}>
                <td>{i.test_name}</td>
                <td>{i.requested_at.replace("T", " ")}</td>
                <td><span className={`pill inv-${i.status}`}>{INV_LABEL[i.status]}</span>{i.overdue && <span className="pill overdue">Overdue</span>}</td>
                <td>{i.result || <span className="muted">-</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Appointments</h2>
      {p.appointments.length === 0 ? <p className="muted">None. <Link to="/appointments">Book one</Link>.</p> : (
        <table className="table">
          <thead><tr><th>Department</th><th>Slot</th><th>Type</th><th>Channel</th><th>Status</th></tr></thead>
          <tbody>
            {p.appointments.map((a) => (
              <tr key={a.id}>
                <td>{a.department}</td>
                <td>{a.slot_start?.replace("T", " ") || <span className="muted">Not yet scheduled</span>}</td>
                <td>{a.appointment_type}</td>
                <td>{a.channel}</td>
                <td><span className={`pill st-${a.status}`}>{APPT_LABEL[a.status]}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {p.referrals.length > 0 && (
        <>
          <h2>Health camp referrals</h2>
          <table className="table">
            <thead><tr><th>Camp</th><th>Reason</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {p.referrals.map((r) => (
                <tr key={r.id}>
                  <td>{r.campaign}<div className="muted small">screened {r.screened_on}</div></td>
                  <td>{r.reason}</td>
                  <td><span className={`pill rs-${r.status}`}>{REF_LABEL[r.status]}</span></td>
                  <td><Link to={`/referrals?open=${r.id}`}>Open</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <div className="row between">
        <h2>Follow-up actions</h2>
        <button className="btn small" onClick={() => setShowFU(!showFU)}>{showFU ? "Close" : "+ Add follow-up"}</button>
      </div>
      {showFU && <FollowUpForm actor={actor} patientId={p.id} onCreated={() => { setShowFU(false); load(); }} />}
      <FollowUpTable tasks={p.followups} onUpdate={updateFU} hidePatient />
    </>
  );
}

export function PatientCard({ p }) {
  return (
    <div className="card patient-card">
      <div><b>Age / Sex:</b> {p.age ?? "-"} / {p.sex ?? "-"}</div>
      <div><b>DOB:</b> {p.date_of_birth ?? "-"}</div>
      <div><b>Phone:</b> {p.phone ?? "-"}</div>
      <div><b>Emergency:</b> {p.emergency_contact ?? "-"}</div>
      <div><b>Allergies:</b> {p.allergies.length ? <span className="allergy">{p.allergies.join(", ")}</span> : "None recorded"}</div>
      <div><b>Conditions:</b> {p.conditions.join(", ") || "-"}</div>
      <div><b>Medications:</b> {p.medications.join(", ") || "-"}</div>
    </div>
  );
}
