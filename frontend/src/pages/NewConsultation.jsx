import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { useApp } from "../App.jsx";
import { PatientCard } from "./PatientDetail.jsx";

export default function NewConsultation() {
  const { actor } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [patients, setPatients] = useState([]);
  const [patientId, setPatientId] = useState(params.get("patient") || "");
  const [language, setLanguage] = useState("en");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/patients").then(setPatients).catch((e) => setError(e.message));
  }, []);

  const patient = patients.find((p) => String(p.id) === String(patientId));

  async function start() {
    setBusy(true);
    setError("");
    try {
      const c = await api.post("/consultations", {
        patient_id: Number(patientId), clinician: actor, language, consent_confirmed: consent,
      });
      navigate(`/consult/${c.id}`);
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <>
      <div className="page-head"><h1>New consultation</h1></div>
      {error && <div className="error">{error}</div>}
      <div className="card stack">
        <label>
          Patient
          <select value={patientId} onChange={(e) => setPatientId(e.target.value)}>
            <option value="">Select a patient...</option>
            {patients.map((p) => (
              <option key={p.id} value={p.id}>{p.full_name} - {p.mrn} - {p.age ?? "?"}y {p.sex ?? ""}</option>
            ))}
          </select>
        </label>
        {patient && <PatientCard p={patient} />}

        <label>
          Consultation language
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="en">English</option>
            <option value="sw">Kiswahili</option>
            <option value="mixed">Mixed English / Kiswahili</option>
          </select>
        </label>

        <div className="consent">
          <p><b>Consent script</b> (read to the patient):</p>
          <p className="muted">
            "With your permission, this consultation will be recorded so a computer can help me write your notes.
            I will check and approve everything before it goes into your record. You can say no, and it will not
            affect your care."
            <br />
            <i>"Kwa ruhusa yako, mazungumzo haya yatarekodiwa ili kompyuta inisaidie kuandika maelezo yako.
            Nitakagua na kuidhinisha kila kitu kabla hakijaingia kwenye rekodi yako. Unaweza kukataa, na haitaathiri matibabu yako."</i>
          </p>
          <label className="check">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            The patient has given verbal consent to recording and AI-assisted documentation.
          </label>
        </div>

        <div>
          <button className="btn primary" disabled={!patientId || !consent || busy} onClick={start}>
            Start consultation
          </button>
          {!consent && patientId && <span className="muted"> Consent is required to start.</span>}
        </div>
      </div>
    </>
  );
}
