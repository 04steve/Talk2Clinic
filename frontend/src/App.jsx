import { createContext, useContext, useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api } from "./api.js";
import Dashboard from "./pages/Dashboard.jsx";
import Patients from "./pages/Patients.jsx";
import PatientDetail from "./pages/PatientDetail.jsx";
import NewConsultation from "./pages/NewConsultation.jsx";
import ConsultationPage from "./pages/ConsultationPage.jsx";
import Investigations from "./pages/Investigations.jsx";
import Appointments from "./pages/Appointments.jsx";
import Referrals from "./pages/Referrals.jsx";
import FollowUps from "./pages/FollowUps.jsx";

const AppCtx = createContext(null);
export const useApp = () => useContext(AppCtx);

export default function App() {
  const [actor, setActor] = useState(() => localStorage.getItem("t2c_actor") || "Dr. Demo Clinician");
  const [health, setHealth] = useState(null);

  useEffect(() => {
    localStorage.setItem("t2c_actor", actor);
  }, [actor]);

  useEffect(() => {
    api.get("/health").then(setHealth).catch(() => setHealth({ offline: true }));
  }, []);

  return (
    <AppCtx.Provider value={{ actor, health }}>
      <div className="layout">
        <aside className="sidebar">
          <div className="brand">
            Talk<span>2</span>Clinic
          </div>
          <nav>
            <NavLink to="/" end>Dashboard</NavLink>
            <div className="nav-group">Clinical</div>
            <NavLink to="/consult/new">New consultation</NavLink>
            <NavLink to="/patients">Patients</NavLink>
            <NavLink to="/investigations">Investigations</NavLink>
            <div className="nav-group">Front desk & outreach</div>
            <NavLink to="/appointments">Appointments</NavLink>
            <NavLink to="/referrals">Camp referrals</NavLink>
            <NavLink to="/followups">Follow-up queue</NavLink>
          </nav>
          <div className="sidebar-foot">
            <label>
              Signed in as
              <input value={actor} onChange={(e) => setActor(e.target.value)} />
            </label>
            <SystemStatus health={health} />
            <p className="tagline">AI assists. Clinicians decide.</p>
          </div>
        </aside>
        <main className="content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/patients" element={<Patients />} />
            <Route path="/patients/:id" element={<PatientDetail />} />
            <Route path="/consult/new" element={<NewConsultation />} />
            <Route path="/consult/:id" element={<ConsultationPage />} />
            <Route path="/investigations" element={<Investigations />} />
            <Route path="/appointments" element={<Appointments />} />
            <Route path="/referrals" element={<Referrals />} />
            <Route path="/followups" element={<FollowUps />} />
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        </main>
      </div>
    </AppCtx.Provider>
  );
}

function SystemStatus({ health }) {
  if (!health) return <div className="sys">Checking system...</div>;
  if (health.offline) return <div className="sys bad">Server offline</div>;
  return (
    <div className="sys">
      <div className={health.claude ? "ok" : "bad"}>
        {health.claude ? "●" : "○"} Claude {health.claude ? "connected" : "not configured"}
      </div>
      <div className={health.stt ? "ok" : "warn"}>
        {health.stt ? "●" : "○"} Speech-to-text {health.stt ? "ready" : "not installed"}
      </div>
    </div>
  );
}
