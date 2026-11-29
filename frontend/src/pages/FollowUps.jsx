import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { todayISO } from "./Appointments.jsx";

const KIND = {
  followup: ["Follow-up", "k-followup"], booking: ["Booking", "k-booking"], referral: ["Camp referral", "k-referral"],
  investigation: ["Lab delay", "k-investigation"], result: ["Result review", "k-result"],
};

export default function FollowUps() {
  const { actor } = useApp();
  const [queue, setQueue] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [taskView, setTaskView] = useState("open");
  const [kind, setKind] = useState("all");
  const [showNew, setShowNew] = useState(false);
  const [error, setError] = useState("");

  const load = () => Promise.all([
    api.get("/worklist").then(setQueue),
    api.get(`/followups?status=${taskView}`).then(setTasks),
  ]).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [taskView]);

  async function update(f, body) {
    setError("");
    try {
      await api.patch(`/followups/${f.id}`, { ...body, actor });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  const shown = queue.filter((q) => kind === "all" || q.kind === kind);
  const overdue = queue.filter((q) => q.overdue).length;

  return (
    <>
      <div className="page-head">
        <h1>Follow-up work queue</h1>
        <button className="btn primary" onClick={() => setShowNew(!showNew)}>{showNew ? "Close" : "+ New follow-up action"}</button>
      </div>
      {error && <div className="error">{error}</div>}
      {showNew && <FollowUpForm actor={actor} onCreated={() => { setShowNew(false); load(); }} />}

      <p className="muted">
        Everything waiting on someone, in one list: follow-up actions, unconfirmed bookings, camp referrals not yet booked,
        delayed lab tests and results awaiting review. <b className="text-red">{overdue} overdue.</b>
      </p>
      <div className="filters">
        <button className={`chip ${kind === "all" ? "active" : ""}`} onClick={() => setKind("all")}>All ({queue.length})</button>
        {Object.entries(KIND).map(([k, [label]]) => {
          const n = queue.filter((q) => q.kind === k).length;
          return n ? <button key={k} className={`chip ${kind === k ? "active" : ""}`} onClick={() => setKind(k)}>{label} ({n})</button> : null;
        })}
      </div>
      <table className="table">
        <thead><tr><th>Type</th><th>What needs doing</th><th>Patient</th><th>Responsible</th><th>Due</th><th></th></tr></thead>
        <tbody>
          {shown.map((q) => (
            <tr key={`${q.kind}-${q.id}`} className={q.overdue ? "row-overdue" : ""}>
              <td><span className={`pill ${KIND[q.kind][1]}`}>{KIND[q.kind][0]}</span></td>
              <td>{q.title}</td>
              <td>{q.patient_id ? <Link to={`/patients/${q.patient_id}`}>{q.patient_name}</Link> : q.patient_name || "-"}</td>
              <td className={q.responsible === "Unassigned" ? "text-red" : ""}>{q.responsible}</td>
              <td>{q.due}{q.overdue && <span className="pill overdue">Overdue</span>}</td>
              <td><Link to={q.link}>Open</Link></td>
            </tr>
          ))}
        </tbody>
      </table>
      {shown.length === 0 && <p className="muted">Nothing waiting. 🎉</p>}

      <div className="row between mt2">
        <h2>Follow-up actions</h2>
        <div className="filters">
          {["open", "done", "cancelled", "all"].map((s) => (
            <button key={s} className={`chip ${taskView === s ? "active" : ""}`} onClick={() => setTaskView(s)}>{s}</button>
          ))}
        </div>
      </div>
      <FollowUpTable tasks={tasks} onUpdate={update} />
    </>
  );
}

export function FollowUpTable({ tasks, onUpdate, hidePatient }) {
  if (!tasks.length) return <p className="muted">No follow-up actions.</p>;
  return (
    <table className="table">
      <thead><tr><th>Action</th>{!hidePatient && <th>Patient</th>}<th>Responsible</th><th>Due</th><th>Status</th><th></th></tr></thead>
      <tbody>
        {tasks.map((f) => (
          <tr key={f.id} className={f.overdue ? "row-overdue" : ""}>
            <td>{f.action}{f.notes && <div className="muted small">{f.notes}</div>}<div className="muted small">from {f.source_type}{f.source_id ? ` #${f.source_id}` : ""} · by {f.created_by}</div></td>
            {!hidePatient && <td>{f.patient_id ? <Link to={`/patients/${f.patient_id}`}>{f.patient_name}</Link> : "-"}</td>}
            <td>{f.assigned_to}</td>
            <td>{f.due_date}{f.overdue && <span className="pill overdue">Overdue</span>}</td>
            <td>
              <span className={`pill fs-${f.status}`}>{f.status}</span>
              {f.completed_by && <div className="muted small">{f.completed_by}, {f.completed_at?.replace("T", " ")}</div>}
            </td>
            <td>
              {f.status === "open" && onUpdate && (
                <span className="row">
                  <button className="btn small primary" onClick={() => { const notes = window.prompt("Outcome / notes (optional):", ""); if (notes !== null) onUpdate(f, { status: "done", notes: notes || f.notes }); }}>Done</button>
                  <button className="btn small ghost" onClick={() => onUpdate(f, { status: "cancelled" })}>Cancel</button>
                </span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function FollowUpForm({ actor, onCreated, patientId, sourceType = "manual", sourceId = null, defaultAction = "" }) {
  const [patients, setPatients] = useState([]);
  const [f, setF] = useState({ patient_id: patientId ? String(patientId) : "", action: defaultAction, due_date: todayISO(7), assigned_to: actor, notes: "" });
  const [error, setError] = useState("");
  useEffect(() => { if (!patientId) api.get("/patients").then(setPatients); }, [patientId]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post("/followups", { ...f, patient_id: f.patient_id ? Number(f.patient_id) : null, source_type: sourceType, source_id: sourceId, actor });
      onCreated();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card form-grid" onSubmit={submit}>
      {error && <div className="error span-all">{error}</div>}
      {!patientId && (
        <label>Patient
          <select value={f.patient_id} onChange={set("patient_id")}>
            <option value="">-</option>
            {patients.map((p) => <option key={p.id} value={p.id}>{p.full_name} - {p.mrn}</option>)}
          </select>
        </label>
      )}
      <label className="span-2">Action *<input required value={f.action} onChange={set("action")} placeholder="e.g. Review chest X-ray and call patient" /></label>
      <label>Due date *<input type="date" required value={f.due_date} onChange={set("due_date")} /></label>
      <label>Responsible *<input required value={f.assigned_to} onChange={set("assigned_to")} /></label>
      <label className="span-all">Notes<input value={f.notes} onChange={set("notes")} /></label>
      <div><button className="btn primary">Save follow-up</button></div>
    </form>
  );
}
