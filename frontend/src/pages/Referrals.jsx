import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { APPT_LABEL, todayISO } from "./Appointments.jsx";

export const REF_LABEL = {
  newly_referred: "Newly referred", awaiting_contact: "Awaiting contact", contact_attempted: "Contact attempted",
  contacted: "Contacted", appointment_booked: "Appointment booked", attended: "Attended",
  follow_up_required: "Follow-up required", closed: "Closed",
};
const OUTCOME = { no_answer: "No answer", wrong_number: "Wrong number", call_back: "Asked to call back", reached: "Reached" };

export default function Referrals() {
  const { actor } = useApp();
  const [params, setParams] = useSearchParams();
  const [view, setView] = useState("outstanding");
  const [rows, setRows] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [openId, setOpenId] = useState(params.get("open") ? Number(params.get("open")) : null);
  const [showNew, setShowNew] = useState(false);
  const [error, setError] = useState("");

  const load = () => Promise.all([
    api.get(`/referrals?view=${view}`).then(setRows),
    api.get("/referrals/campaigns").then(setCampaigns),
  ]).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [view]);

  function open(id) {
    setOpenId(id);
    setParams(id ? { open: id } : {});
  }

  return (
    <>
      <div className="page-head">
        <h1>Health camp referrals</h1>
        <button className="btn primary" onClick={() => setShowNew(!showNew)}>{showNew ? "Close" : "+ Record referral"}</button>
      </div>
      {error && <div className="error">{error}</div>}
      {showNew && <NewReferral actor={actor} onCreated={() => { setShowNew(false); load(); }} />}

      <div className="tiles">
        {campaigns.map((c) => (
          <div key={c.campaign} className={`tile camp ${c.overdue ? "red" : ""}`}>
            <div className="small"><b>{c.campaign}</b></div>
            <div className="camp-stats">
              <span><b>{c.total}</b> referred</span>
              <span><b>{c.waiting}</b> still waiting</span>
              <span><b>{c.booked}</b> booked</span>
              <span><b>{c.attended}</b> attended</span>
              {c.overdue > 0 && <span className="text-red"><b>{c.overdue}</b> overdue</span>}
            </div>
          </div>
        ))}
      </div>

      <div className="filters mt">
        {[["outstanding", "Still waiting"], ["overdue", "Overdue"], ["booked", "Booked / attended"], ["closed", "Closed"], ["all", "All"]].map(([k, l]) => (
          <button key={k} className={`chip ${view === k ? "active" : ""}`} onClick={() => setView(k)}>{l}</button>
        ))}
      </div>

      <div className={openId ? "split" : ""}>
        <table className="table">
          <thead><tr><th>Name</th><th>Reason</th><th>Priority</th><th>Officer</th><th>Status</th><th>Due by</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className={`clickable ${r.overdue ? "row-overdue" : ""} ${openId === r.id ? "row-active" : ""}`} onClick={() => open(r.id)}>
                <td><b>{r.full_name}</b><div className="muted small">{r.location}</div></td>
                <td className="small">{r.reason}<div className="muted">→ {r.destination}</div></td>
                <td><span className={`pill pr-${r.priority}`}>{r.priority}</span></td>
                <td className="small">{r.assigned_officer || <span className="text-red">Unassigned</span>}</td>
                <td><span className={`pill rs-${r.status}`}>{REF_LABEL[r.status]}</span>{r.attempt_count > 0 && <div className="muted small">{r.attempt_count} attempt(s)</div>}</td>
                <td className="small">{r.due_by}{r.overdue && <span className="pill overdue">Overdue</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="muted">No referrals in this view.</p>}
        {openId && <ReferralPanel id={openId} actor={actor} onClose={() => open(null)} onChange={load} />}
      </div>
    </>
  );
}

function ReferralPanel({ id, actor, onClose, onChange }) {
  const [r, setR] = useState(null);
  const [error, setError] = useState("");
  const [outcome, setOutcome] = useState("no_answer");
  const [notes, setNotes] = useState("");
  const [booking, setBooking] = useState(false);

  useEffect(() => { setBooking(false); api.get(`/referrals/${id}`).then(setR).catch((e) => setError(e.message)); }, [id]);

  async function act(fn) {
    setError("");
    try {
      setR(await fn());
      onChange();
    } catch (e) {
      setError(e.message);
    }
  }

  if (!r) return <aside className="card panel">{error || "Loading..."}</aside>;
  const closed = r.status === "closed";

  return (
    <aside className="card panel">
      <div className="row between">
        <h2 className="mt0">{r.full_name}</h2>
        <button className="btn small ghost" onClick={onClose}>✕</button>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="small stack-sm">
        <div><b>Phone:</b> {r.phone || <span className="text-red">No number recorded</span>} · <b>Age/Sex:</b> {r.age ?? "-"} / {r.sex ?? "-"}</div>
        <div><b>Location:</b> {r.location || "-"}</div>
        <div><b>Camp:</b> {r.campaign}, screened {r.screened_on}</div>
        <div><b>Reason:</b> {r.reason}</div>
        <div><b>Refer to:</b> {r.destination} · <b>Due by:</b> {r.due_by} {r.overdue && <span className="pill overdue">Overdue</span>}</div>
        <div><b>Status:</b> <span className={`pill rs-${r.status}`}>{REF_LABEL[r.status]}</span>{r.close_reason && <span className="muted"> ({r.close_reason})</span>}</div>
        <div>
          <b>Patient record:</b>{" "}
          {r.patient_id ? <Link to={`/patients/${r.patient_id}`}>Open profile</Link> : (
            <button className="btn small" onClick={() => act(() => api.post(`/referrals/${r.id}/register`, { actor }))}>Register as patient</button>
          )}
        </div>
      </div>

      <div className="form-row mt">
        <label>Priority (set by staff)
          <select value={r.priority} disabled={closed} onChange={(e) => act(() => api.patch(`/referrals/${r.id}`, { priority: e.target.value, actor }))}>
            <option value="routine">Routine (14 days)</option><option value="soon">Soon (7 days)</option><option value="urgent">Urgent (2 days)</option>
          </select>
        </label>
        <label>Follow-up officer
          <input defaultValue={r.assigned_officer || ""} disabled={closed} onBlur={(e) => e.target.value !== (r.assigned_officer || "") && act(() => api.patch(`/referrals/${r.id}`, { assigned_officer: e.target.value, actor }))} placeholder="Assign someone" />
        </label>
      </div>

      {!closed && (
        <>
          <h3 className="mt">Log a contact attempt</h3>
          <div className="row">
            <select value={outcome} onChange={(e) => setOutcome(e.target.value)}>
              {Object.entries(OUTCOME).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <input className="grow" placeholder="Notes (optional)" value={notes} onChange={(e) => setNotes(e.target.value)} />
            <button className="btn primary small" onClick={() => act(async () => { const res = await api.post(`/referrals/${r.id}/attempts`, { outcome, notes, actor }); setNotes(""); return res; })}>Save</button>
          </div>
          <p className="muted small">Reaching the person does not close the referral. It stays on the list until booked or closed by staff.</p>
        </>
      )}

      <h3 className="mt">Contact history</h3>
      {r.attempts.length === 0 ? <p className="muted small">No contact attempts yet.</p> : (
        <ul className="timeline">
          {r.attempts.map((a, i) => (
            <li key={i}><b className={a.outcome === "reached" ? "text-green" : ""}>{OUTCOME[a.outcome]}</b> <span className="muted small">{a.at.replace("T", " ")} · {a.by}</span>{a.notes && <div className="small">{a.notes}</div>}</li>
          ))}
        </ul>
      )}

      <h3 className="mt">Appointments</h3>
      {r.appointments.length === 0 && <p className="muted small">None booked.</p>}
      {r.appointments.map((a) => (
        <div key={a.id} className="small">{a.department} · {a.slot_start?.replace("T", " ")} · <span className={`pill`}>{APPT_LABEL[a.status]}</span></div>
      ))}

      {!closed && (
        <div className="row mt">
          {["newly_referred", "awaiting_contact", "contact_attempted", "contacted", "follow_up_required"].includes(r.status) && (
            <button className="btn primary small" onClick={() => setBooking(!booking)}>{booking ? "Hide booking" : "Book appointment"}</button>
          )}
          {r.status === "attended" && (
            <button className="btn small" onClick={() => act(() => api.patch(`/referrals/${r.id}`, { status: "follow_up_required", actor }))}>Mark follow-up required</button>
          )}
          <button className="btn small danger" onClick={() => {
            const reason = window.prompt("Reason for closing this referral:");
            if (reason) act(() => api.patch(`/referrals/${r.id}`, { status: "closed", close_reason: reason, actor }));
          }}>Close referral</button>
        </div>
      )}
      {booking && <SlotPicker department={r.destination} onPick={(slot, language) => act(async () => { const res = await api.post(`/referrals/${r.id}/book`, { slot_start: slot, language, actor }); setBooking(false); return res; })} />}
    </aside>
  );
}

function SlotPicker({ department, onPick }) {
  const [day, setDay] = useState(todayISO(1));
  const [slots, setSlots] = useState([]);
  const [language, setLanguage] = useState("en");
  useEffect(() => { api.get(`/slots?department=${encodeURIComponent(department)}&day=${day}`).then(setSlots); }, [department, day]);
  const free = slots.filter((s) => !s.appointment && !s.past);
  return (
    <div className="card mt">
      <div className="row">
        <b className="small">{department}</b>
        <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
        <select value={language} onChange={(e) => setLanguage(e.target.value)}><option value="en">English</option><option value="sw">Kiswahili</option></select>
      </div>
      <div className="mini-slots mt">
        {free.length === 0 && <span className="muted small">No free slots on this day.</span>}
        {free.map((s) => <button key={s.start} className="chip" onClick={() => onPick(s.start, language)}>{s.start.slice(11, 16)}</button>)}
      </div>
    </div>
  );
}

function NewReferral({ actor, onCreated }) {
  const [depts, setDepts] = useState([]);
  const [f, setF] = useState({ full_name: "", phone: "", age: "", sex: "", location: "", campaign: "", screened_on: todayISO(), reason: "", destination: "General OPD", priority: "routine", assigned_officer: "" });
  const [error, setError] = useState("");
  useEffect(() => { api.get("/departments").then(setDepts); }, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post("/referrals", { ...f, age: f.age ? Number(f.age) : null, sex: f.sex || null, assigned_officer: f.assigned_officer || null, actor });
      onCreated();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      {error && <div className="error span-all">{error}</div>}
      <label>Full name *<input required value={f.full_name} onChange={set("full_name")} /></label>
      <label>Phone<input value={f.phone} onChange={set("phone")} /></label>
      <label>Age<input type="number" min="0" max="120" value={f.age} onChange={set("age")} /></label>
      <label>Sex<select value={f.sex} onChange={set("sex")}><option value="">-</option><option>F</option><option>M</option></select></label>
      <label>Location / village<input value={f.location} onChange={set("location")} /></label>
      <label>Health camp *<input required value={f.campaign} onChange={set("campaign")} placeholder="e.g. Kibera Community Health Camp - Nov 2026" /></label>
      <label>Date screened *<input type="date" required value={f.screened_on} onChange={set("screened_on")} /></label>
      <label>Refer to<select value={f.destination} onChange={set("destination")}>{depts.map((d) => <option key={d.name}>{d.name}</option>)}</select></label>
      <label>Priority (staff decision)<select value={f.priority} onChange={set("priority")}><option value="routine">Routine</option><option value="soon">Soon</option><option value="urgent">Urgent</option></select></label>
      <label>Follow-up officer<input value={f.assigned_officer} onChange={set("assigned_officer")} /></label>
      <label className="span-all">Reason for referral *<textarea rows={2} required value={f.reason} onChange={set("reason")} /></label>
      <div><button className="btn primary">Save referral</button></div>
    </form>
  );
}
