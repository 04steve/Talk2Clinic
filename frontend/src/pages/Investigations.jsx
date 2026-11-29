import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, INV_LABEL } from "../api.js";
import { useApp } from "../App.jsx";

const FLOW = ["requested", "awaiting_sample", "sample_collected", "processing", "completed", "result_available", "reviewed"];

export default function Investigations() {
  const { actor } = useApp();
  const [rows, setRows] = useState([]);
  const [filter, setFilter] = useState("open");
  const [error, setError] = useState("");

  const load = () => api.get("/investigations").then(setRows).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function advance(i, status) {
    setError("");
    let result;
    if (status === "result_available" && !i.result) {
      result = window.prompt(`Enter result for ${i.test_name} (${i.patient_name}):`);
      if (!result) return;
    }
    try {
      await api.patch(`/investigations/${i.id}`, { status, result, actor });
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  const shown = rows.filter((i) =>
    filter === "all" ? true :
    filter === "overdue" ? i.overdue :
    filter === "review" ? i.status === "result_available" :
    !["reviewed", "cancelled"].includes(i.status)
  );

  return (
    <>
      <div className="page-head"><h1>Investigations</h1></div>
      {error && <div className="error">{error}</div>}
      <div className="filters">
        {[["open", "Open"], ["overdue", "Overdue"], ["review", "Awaiting review"], ["all", "All"]].map(([k, l]) => (
          <button key={k} className={`chip ${filter === k ? "active" : ""}`} onClick={() => setFilter(k)}>{l}</button>
        ))}
      </div>
      <table className="table">
        <thead><tr><th>Patient</th><th>Test</th><th>Ordered by</th><th>Requested</th><th>Status</th><th>Result</th><th>Next step</th></tr></thead>
        <tbody>
          {shown.map((i) => {
            const next = FLOW[FLOW.indexOf(i.status) + 1];
            return (
              <tr key={i.id} className={i.overdue ? "row-overdue" : ""}>
                <td><Link to={`/patients/${i.patient_id}`}>{i.patient_name}</Link></td>
                <td>{i.test_name}</td>
                <td>{i.ordered_by}</td>
                <td>{i.requested_at.replace("T", " ")}</td>
                <td><span className={`pill inv-${i.status}`}>{INV_LABEL[i.status]}</span>{i.overdue && <span className="pill overdue">Overdue</span>}</td>
                <td>{i.result || <span className="muted">-</span>}</td>
                <td>
                  {next && <button className="btn small" onClick={() => advance(i, next)}>Mark {INV_LABEL[next].toLowerCase()}</button>}
                  {!["reviewed", "cancelled"].includes(i.status) && (
                    <button className="btn small ghost" onClick={() => advance(i, "cancelled")}>Cancel</button>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {shown.length === 0 && <p className="muted">Nothing here.</p>}
    </>
  );
}
