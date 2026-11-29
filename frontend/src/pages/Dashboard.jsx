import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, INV_LABEL, STATUS_LABEL } from "../api.js";
import { DailyBars, StatusBars } from "../components/Charts.jsx";
import { APPT_LABEL } from "./Appointments.jsx";
import { REF_LABEL } from "./Referrals.jsx";

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [consults, setConsults] = useState([]);
  const [queue, setQueue] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.get("/dashboard"), api.get("/consultations"), api.get("/worklist")])
      .then(([s, c, q]) => { setStats(s); setConsults(c); setQueue(q); })
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="error">{error}</div>;
  if (!stats) return <p>Loading...</p>;

  const tiles = [
    ["Registered patients", stats.patients, "", "/patients"],
    ["Consultations today", stats.consultations_today, "", "/consult/new"],
    ["Notes awaiting approval", stats.awaiting_approval, stats.awaiting_approval ? "amber" : "", "/"],
    ["Pending booking requests", stats.pending_bookings, stats.pending_bookings ? "amber" : "", "/appointments"],
    ["Appointments today", stats.appointments_today, "", "/appointments"],
    ["Camp referrals still waiting", stats.referrals_waiting, stats.referrals_overdue ? "red" : "", "/referrals"],
    ["Open investigations", stats.open_investigations, stats.overdue_investigations ? "red" : "", "/investigations"],
    ["Results awaiting review", stats.results_awaiting_review, stats.results_awaiting_review ? "amber" : "", "/investigations"],
    ["Open follow-ups", stats.followups_open, stats.followups_overdue ? "red" : "", "/followups"],
  ];
  const sub = {
    "Camp referrals still waiting": stats.referrals_overdue && `${stats.referrals_overdue} overdue`,
    "Open investigations": stats.overdue_investigations && `${stats.overdue_investigations} overdue`,
    "Open follow-ups": stats.followups_overdue && `${stats.followups_overdue} overdue`,
  };
  const ch = stats.charts;

  return (
    <>
      <div className="page-head">
        <h1>Dashboard</h1>
        <Link className="btn primary" to="/consult/new">+ New consultation</Link>
      </div>
      <div className="tiles">
        {tiles.map(([label, value, tone, to]) => (
          <Link key={label} to={to} className={`tile ${tone}`}>
            <div className="tile-value">{value}</div>
            <div className="tile-label">{label}</div>
            {sub[label] ? <div className="tile-sub">⚠ {sub[label]}</div> : null}
          </Link>
        ))}
      </div>

      <div className="grid-2 mt2">
        <div className="card">
          <h3>Consultations, last 14 days</h3>
          <DailyBars data={ch.consultations_per_day} label="Consultations per day, last 14 days" />
        </div>
        <div className="card">
          <div className="row between"><h3>Needs attention</h3><Link to="/followups" className="small">Full work queue →</Link></div>
          {queue.length === 0 ? <p className="muted">Nothing waiting.</p> : (
            <ul className="attention">
              {queue.slice(0, 7).map((q) => (
                <li key={`${q.kind}-${q.id}`}>
                  {q.overdue ? <span className="pill overdue">Overdue</span> : <span className="pill">Due {q.due}</span>}
                  <Link to={q.link}>{q.title}</Link>
                  <span className="muted small"> · {q.patient_name}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="card">
          <h3>Appointments by status</h3>
          <StatusBars data={ch.appointment_status} labels={APPT_LABEL} order={["requested", "confirmed", "attended", "no_show", "cancelled", "rejected"]} />
        </div>
        <div className="card">
          <h3>Investigations by status</h3>
          <StatusBars data={ch.investigation_status} labels={INV_LABEL} order={Object.keys(INV_LABEL)} />
        </div>
        <div className="card">
          <h3>Camp referral follow-up progress</h3>
          <StatusBars data={ch.referral_status} labels={REF_LABEL} order={Object.keys(REF_LABEL)} />
        </div>
        <div className="card">
          <h3>Recent consultations</h3>
          {consults.length === 0 ? <p className="muted">No consultations yet. <Link to="/consult/new">Start one</Link>.</p> : (
            <ul className="attention">
              {consults.slice(0, 7).map((c) => (
                <li key={c.id}>
                  <span className={`pill s-${c.status}`}>{STATUS_LABEL[c.status]}</span>
                  <Link to={`/consult/${c.id}`}>{c.patient_name}</Link>
                  <span className="muted small"> · {c.created_at.replace("T", " ")} · {c.clinician}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </>
  );
}
