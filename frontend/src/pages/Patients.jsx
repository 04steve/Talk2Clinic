import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useApp } from "../App.jsx";

const splitList = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);

export default function Patients() {
  const { actor } = useApp();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [patients, setPatients] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ full_name: "", date_of_birth: "", sex: "", phone: "", emergency_contact: "", allergies: "", conditions: "", medications: "" });
  const [error, setError] = useState("");

  useEffect(() => {
    const t = setTimeout(() => {
      api.get(`/patients?q=${encodeURIComponent(q)}`).then(setPatients).catch((e) => setError(e.message));
    }, 200);
    return () => clearTimeout(t);
  }, [q]);

  async function register(e) {
    e.preventDefault();
    setError("");
    try {
      const p = await api.post("/patients", {
        ...form,
        date_of_birth: form.date_of_birth || null,
        allergies: splitList(form.allergies),
        conditions: splitList(form.conditions),
        medications: splitList(form.medications),
        actor,
      });
      navigate(`/patients/${p.id}`);
    } catch (err) {
      setError(err.message);
    }
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <div className="page-head">
        <h1>Patients</h1>
        <button className="btn" onClick={() => setShowForm(!showForm)}>{showForm ? "Cancel" : "+ Register patient"}</button>
      </div>
      {error && <div className="error">{error}</div>}

      {showForm && (
        <form className="card form-grid" onSubmit={register}>
          <label>Full name *<input required value={form.full_name} onChange={set("full_name")} /></label>
          <label>Date of birth<input type="date" value={form.date_of_birth} onChange={set("date_of_birth")} /></label>
          <label>Sex<select value={form.sex} onChange={set("sex")}><option value="">-</option><option>F</option><option>M</option></select></label>
          <label>Phone<input value={form.phone} onChange={set("phone")} /></label>
          <label>Emergency contact<input value={form.emergency_contact} onChange={set("emergency_contact")} /></label>
          <label>Allergies (comma separated)<input value={form.allergies} onChange={set("allergies")} placeholder="e.g. Penicillin" /></label>
          <label>Conditions<input value={form.conditions} onChange={set("conditions")} /></label>
          <label>Medications<input value={form.medications} onChange={set("medications")} /></label>
          <div><button className="btn primary">Register</button></div>
        </form>
      )}

      <input className="search" placeholder="Search by name, MRN or phone..." value={q} onChange={(e) => setQ(e.target.value)} />
      <table className="table">
        <thead><tr><th>MRN</th><th>Name</th><th>Age / Sex</th><th>Phone</th><th>Allergies</th><th></th></tr></thead>
        <tbody>
          {patients.map((p) => (
            <tr key={p.id}>
              <td>{p.mrn}</td>
              <td><Link to={`/patients/${p.id}`}>{p.full_name}</Link></td>
              <td>{p.age ?? "-"} / {p.sex ?? "-"}</td>
              <td>{p.phone}</td>
              <td>{p.allergies.length ? <span className="allergy">{p.allergies.join(", ")}</span> : <span className="muted">None recorded</span>}</td>
              <td><Link to={`/consult/new?patient=${p.id}`}>Consult</Link></td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
