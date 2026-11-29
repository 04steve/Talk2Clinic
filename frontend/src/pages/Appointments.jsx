import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useApp } from "../App.jsx";

export const APPT_LABEL = {
  requested: "Pending confirmation", confirmed: "Confirmed", attended: "Attended", no_show: "Did not attend",
  rejected: "Rejected", cancelled: "Cancelled",
};
const CHANNEL = { phone: "📞 Phone", online: "🌐 Online", walk_in: "🚶 Walk-in", referral: "🏕 Camp referral" };

export function todayISO(offset = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toLocaleDateString("en-CA");
}
const fmtTime = (iso) => iso.slice(11, 16);
const fmtDT = (iso) => iso?.replace("T", " ");

export default function Appointments() {
  const { actor } = useApp();
  const [departments, setDepartments] = useState([]);
  const [dept, setDept] = useState("General OPD");
  const [day, setDay] = useState(todayISO(1));
  const [slots, setSlots] = useState([]);
  const [pending, setPending] = useState([]);
  const [selected, setSelected] = useState(null); // {mode:'confirm'|'reschedule', appt}
  const [showNew, setShowNew] = useState(false);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState("");

  const loadSlots = () => api.get(`/slots?department=${encodeURIComponent(dept)}&day=${day}`).then(setSlots).catch((e) => setError(e.message));
  const loadPending = () => api.get("/appointments?status=requested").then(setPending).catch((e) => setError(e.message));

  useEffect(() => { api.get("/departments").then(setDepartments); loadPending(); }, []);
  useEffect(() => { loadSlots(); }, [dept, day]);

  async function act(fn) {
    setError("");
    try {
      const res = await fn();
      await Promise.all([loadSlots(), loadPending()]);
      return res;
    } catch (e) {
      setError(e.message);
    }
  }

  async function pickSlot(slot) {
    if (!selected) return;
    const { mode, appt } = selected;
    const res = await act(() => api.post(`/appointments/${appt.id}/${mode}`, { slot_start: slot.start, actor }));
    if (res) {
      setSelected(null);
      setMessage(res);
    }
  }

  function startSelect(mode, appt) {
    setSelected({ mode, appt });
    setDept(appt.department);
    if (appt.preferred_date) setDay(appt.preferred_date);
    setMessage(null);
  }

  async function setStatus(appt, status) {
    let reason;
    if (status === "rejected" || status === "cancelled") {
      reason = window.prompt(`Reason for ${status === "rejected" ? "rejecting" : "cancelling"} (${appt.requester_name}):`);
      if (!reason) return;
    }
    await act(() => api.post(`/appointments/${appt.id}/status`, { status, reason, actor }));
  }

  const free = slots.filter((s) => !s.appointment && !s.past).length;

  return (
    <>
      <div className="page-head">
        <h1>Appointments & bookings</h1>
        <button className="btn primary" onClick={() => setShowNew(!showNew)}>{showNew ? "Close" : "+ New booking request"}</button>
      </div>
      {error && <div className="error">{error}</div>}
      {showNew && <NewRequest departments={departments} actor={actor} onCreated={() => { setShowNew(false); loadPending(); }} />}

      {message?.confirmation_message && (
        <div className="card confirm-msg">
          <b>✔ Booked: {message.requester_name}, {message.department}, {fmtDT(message.slot_start)}</b>
          <p className="muted small">Confirmation message to read out or send ({message.language === "sw" ? "Kiswahili" : "English"}):</p>
          <blockquote>{message.confirmation_message}</blockquote>
          <div className="row">
            <button className="btn small" onClick={() => navigator.clipboard?.writeText(message.confirmation_message)}>Copy message</button>
            <button className="btn small ghost" onClick={() => setMessage(null)}>Dismiss</button>
          </div>
        </div>
      )}

      <div className="appt-layout">
        <section>
          <h2 className="mt0">Pending requests <span className="pill warn">{pending.length}</span></h2>
          {pending.length === 0 && <p className="muted">No pending booking requests.</p>}
          {pending.map((a) => (
            <div key={a.id} className={`card req ${selected?.appt.id === a.id ? "req-active" : ""} ${a.waiting_hours > 24 ? "req-late" : ""}`}>
              <div className="row between">
                <b>{a.patient_id ? <Link to={`/patients/${a.patient_id}`}>{a.requester_name}</Link> : a.requester_name}</b>
                <span className="muted small">{CHANNEL[a.channel]} · {a.language === "sw" ? "Kiswahili" : "English"}</span>
              </div>
              <div className="small">{a.department} · {a.appointment_type} {a.requester_phone && `· ${a.requester_phone}`}</div>
              {a.request_notes && <div className="small note-quote">"{a.request_notes}"</div>}
              <div className="small muted">
                Preferred: {a.preferred_date || "any"} · waiting {a.waiting_hours}h {a.waiting_hours > 24 && <span className="pill overdue">Over 24h</span>}
                {!a.patient_id && <span className="pill">Not registered</span>}
              </div>
              <div className="row mt">
                {selected?.appt.id === a.id ? (
                  <><span className="small"><b>Choose a free slot on the right →</b></span>
                    <button className="btn small ghost" onClick={() => setSelected(null)}>Cancel</button></>
                ) : (
                  <><button className="btn small primary" onClick={() => startSelect("confirm", a)}>Choose slot & confirm</button>
                    <button className="btn small danger" onClick={() => setStatus(a, "rejected")}>Reject</button></>
                )}
              </div>
            </div>
          ))}
        </section>

        <section>
          <div className="row between">
            <h2 className="mt0">Schedule</h2>
            <span className="muted small">{free} free slot(s)</span>
          </div>
          <div className="row mb">
            <select value={dept} onChange={(e) => setDept(e.target.value)}>
              {departments.map((d) => <option key={d.name}>{d.name}</option>)}
            </select>
            <button className="btn small" onClick={() => setDay(shift(day, -1))}>◀</button>
            <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
            <button className="btn small" onClick={() => setDay(shift(day, 1))}>▶</button>
            <button className="btn small ghost" onClick={() => setDay(todayISO())}>Today</button>
          </div>
          {selected && (
            <div className="notice">
              {selected.mode === "confirm" ? "Confirming" : "Rescheduling"} <b>{selected.appt.requester_name}</b>, click a free slot.
            </div>
          )}
          {slots.length === 0 ? <p className="muted">Clinic closed on this day.</p> : (
            <div className="slots">
              {slots.map((s) => {
                const a = s.appointment;
                if (!a) {
                  return (
                    <button key={s.start} className={`slot free ${selected && !s.past ? "pickable" : ""}`} disabled={s.past || !selected} onClick={() => pickSlot(s)}>
                      <span className="slot-time">{fmtTime(s.start)}</span>
                      <span className="muted small">{s.past ? "Past" : selected ? "Book here" : "Free"}</span>
                    </button>
                  );
                }
                return (
                  <div key={s.start} className={`slot taken st-${a.status}`}>
                    <span className="slot-time">{fmtTime(s.start)}</span>
                    <span className="slot-name">{a.patient_id ? <Link to={`/patients/${a.patient_id}`}>{a.requester_name}</Link> : a.requester_name}</span>
                    <span className="small muted">{APPT_LABEL[a.status]} · {a.appointment_type}</span>
                    {a.status === "confirmed" && (
                      <span className="slot-actions">
                        <button className="btn small" onClick={() => setStatus(a, "attended")}>Attended</button>
                        <button className="btn small" onClick={() => setStatus(a, "no_show")}>No-show</button>
                        <button className="btn small" onClick={() => startSelect("reschedule", a)}>Reschedule</button>
                        <button className="btn small danger" onClick={() => setStatus(a, "cancelled")}>Cancel</button>
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </>
  );
}

function shift(iso, n) {
  const d = new Date(iso + "T12:00");
  d.setDate(d.getDate() + n);
  return d.toLocaleDateString("en-CA");
}

function NewRequest({ departments, actor, onCreated }) {
  const [patients, setPatients] = useState([]);
  const [f, setF] = useState({ patient_id: "", requester_name: "", requester_phone: "", department: "General OPD", appointment_type: "New visit", channel: "phone", language: "en", request_notes: "", preferred_date: "" });
  const [error, setError] = useState("");
  useEffect(() => { api.get("/patients").then(setPatients); }, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const sw = f.language === "sw";

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post("/appointments", { ...f, patient_id: f.patient_id ? Number(f.patient_id) : null, preferred_date: f.preferred_date || null, actor });
      onCreated();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      {error && <div className="error span-all">{error}</div>}
      <label>Channel
        <select value={f.channel} onChange={set("channel")}>
          <option value="phone">Phone call</option><option value="online">Online request</option><option value="walk_in">Walk-in</option>
        </select>
      </label>
      <label>Caller's language
        <select value={f.language} onChange={set("language")}><option value="en">English</option><option value="sw">Kiswahili</option></select>
      </label>
      <label>Registered patient (optional)
        <select value={f.patient_id} onChange={set("patient_id")}>
          <option value="">Not registered / new caller</option>
          {patients.map((p) => <option key={p.id} value={p.id}>{p.full_name} - {p.mrn}</option>)}
        </select>
      </label>
      {!f.patient_id && <>
        <label>{sw ? "Jina / Name" : "Caller name"} *<input value={f.requester_name} onChange={set("requester_name")} required /></label>
        <label>{sw ? "Simu / Phone" : "Phone"}<input value={f.requester_phone} onChange={set("requester_phone")} /></label>
      </>}
      <label>{sw ? "Kliniki / Department" : "Department"}
        <select value={f.department} onChange={set("department")}>{departments.map((d) => <option key={d.name}>{d.name}</option>)}</select>
      </label>
      <label>Type
        <select value={f.appointment_type} onChange={set("appointment_type")}><option>New visit</option><option>Review</option><option>Procedure</option></select>
      </label>
      <label>{sw ? "Tarehe anayopendelea / Preferred date" : "Preferred date"}<input type="date" value={f.preferred_date} onChange={set("preferred_date")} /></label>
      <label className="span-all">{sw ? "Maelezo (kwa maneno ya mpigaji) / Notes in caller's words" : "Request notes (caller's words)"}
        <textarea rows={2} value={f.request_notes} onChange={set("request_notes")} />
      </label>
      <div><button className="btn primary">Save request</button></div>
    </form>
  );
}
