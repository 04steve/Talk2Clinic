import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";

const ALLOWED = [".webm", ".wav", ".mp3", ".m4a", ".ogg", ".mp4", ".mpeg"];
const MAX_MB = 50;

function uploadWithProgress(url, file, filename, onProgress) {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("file", file, filename);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api${url}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.upload.onload = () => onProgress(100);
    xhr.onload = () => {
      let data = null;
      try { data = JSON.parse(xhr.responseText); } catch { /* ignore */ }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new Error(data?.detail || `Upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Network error during upload."));
    xhr.send(form);
  });
}

export default function CaptureStep({ c, onUpdate, actor }) {
  const { health } = useApp();
  const sttReady = !!health?.stt;
  const [tab, setTab] = useState(sttReady ? "record" : "type");
  const [phase, setPhase] = useState("idle"); // idle | uploading | transcribing
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => { if (health && !health.stt) setTab("type"); }, [health]);

  async function submitAudio(blob, filename) {
    setError("");
    setPhase("uploading");
    setProgress(0);
    try {
      const updated = await uploadWithProgress(`/consultations/${c.id}/audio`, blob, filename, (p) => {
        setProgress(p);
        if (p >= 100) setPhase("transcribing");
      });
      onUpdate(updated);
    } catch (e) {
      setError(e.message);
      setPhase("idle");
    }
  }

  if (phase !== "idle") {
    return (
      <div className="card center">
        {phase === "uploading" ? (
          <>
            <p>Uploading audio... {progress}%</p>
            <div className="progress"><div style={{ width: `${progress}%` }} /></div>
          </>
        ) : (
          <>
            <div className="spinner" />
            <p>Transcribing the recording. This runs after recording, not live, and can take a minute or two.</p>
          </>
        )}
      </div>
    );
  }

  return (
    <div className="card">
      <div className="tabs">
        <button className={tab === "record" ? "active" : ""} onClick={() => setTab("record")}>🎙 Record live</button>
        <button className={tab === "upload" ? "active" : ""} onClick={() => setTab("upload")}>⬆ Upload audio</button>
        <button className={tab === "type" ? "active" : ""} onClick={() => setTab("type")}>⌨ Type / paste transcript</button>
      </div>
      {error && <div className="error">{error}</div>}
      {!sttReady && tab !== "type" && (
        <div className="notice">
          Speech-to-text is not installed on this server, so audio can't be transcribed yet.
          Use <b>Type / paste transcript</b> for now.
        </div>
      )}
      {tab === "record" && <Recorder disabled={!sttReady} onDone={(blob) => submitAudio(blob, "recording.webm")} />}
      {tab === "upload" && <Uploader disabled={!sttReady} onFile={(f) => submitAudio(f, f.name)} />}
      {tab === "type" && <TypeIn c={c} onUpdate={onUpdate} actor={actor} />}
    </div>
  );
}

function Recorder({ onDone, disabled }) {
  const [state, setState] = useState("idle"); // idle | recording | paused | stopped
  const [seconds, setSeconds] = useState(0);
  const [blob, setBlob] = useState(null);
  const [error, setError] = useState("");
  const recRef = useRef(null);
  const chunks = useRef([]);
  const timer = useRef(null);

  useEffect(() => () => {
    clearInterval(timer.current);
    recRef.current?.stream.getTracks().forEach((t) => t.stop());
  }, []);

  const tick = () => { timer.current = setInterval(() => setSeconds((s) => s + 1), 1000); };

  async function start() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("This browser does not support audio recording. Use the upload option instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunks.current = [];
      rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      rec.onstop = () => {
        setBlob(new Blob(chunks.current, { type: rec.mimeType || "audio/webm" }));
        stream.getTracks().forEach((t) => t.stop());
      };
      rec.start(1000);
      recRef.current = rec;
      setSeconds(0);
      setBlob(null);
      setState("recording");
      tick();
    } catch (e) {
      setError(
        e.name === "NotAllowedError"
          ? "Microphone permission was denied. Allow microphone access in the browser and try again."
          : e.name === "NotFoundError"
          ? "No microphone was found on this device."
          : `Could not start recording: ${e.message}`
      );
    }
  }

  function pause() { recRef.current.pause(); clearInterval(timer.current); setState("paused"); }
  function resume() { recRef.current.resume(); tick(); setState("recording"); }
  function stop() { recRef.current.stop(); clearInterval(timer.current); setState("stopped"); }

  const mmss = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

  return (
    <div className="recorder">
      {error && <div className="error">{error}</div>}
      <div className={`rec-indicator ${state}`}>
        {state === "recording" && <><span className="dot" /> RECORDING</>}
        {state === "paused" && "PAUSED"}
        {state === "idle" && "Not recording"}
        {state === "stopped" && "Recording finished"}
        <span className="timer">{mmss}</span>
      </div>
      <div className="row">
        {(state === "idle" || state === "stopped") && (
          <button className="btn primary" disabled={disabled} onClick={start}>{state === "stopped" ? "Record again" : "Start recording"}</button>
        )}
        {state === "recording" && <button className="btn" onClick={pause}>Pause</button>}
        {state === "paused" && <button className="btn" onClick={resume}>Resume</button>}
        {(state === "recording" || state === "paused") && <button className="btn danger" onClick={stop}>Stop</button>}
      </div>
      {blob && state === "stopped" && (
        <div className="stack">
          <audio controls src={URL.createObjectURL(blob)} />
          <div><button className="btn primary" onClick={() => onDone(blob)}>Submit for transcription</button></div>
        </div>
      )}
    </div>
  );
}

function Uploader({ onFile, disabled }) {
  const [error, setError] = useState("");
  function pick(e) {
    setError("");
    const f = e.target.files?.[0];
    if (!f) return;
    const ext = f.name.slice(f.name.lastIndexOf(".")).toLowerCase();
    if (!ALLOWED.includes(ext)) return setError(`Unsupported file type ${ext}. Allowed: ${ALLOWED.join(", ")}`);
    if (f.size > MAX_MB * 1024 * 1024) return setError(`File is larger than ${MAX_MB} MB.`);
    if (f.size === 0) return setError("The file is empty.");
    onFile(f);
  }
  return (
    <div className="stack">
      {error && <div className="error">{error}</div>}
      <p className="muted">Audio files up to {MAX_MB} MB: {ALLOWED.join(", ")}</p>
      <input type="file" accept={ALLOWED.join(",")} onChange={pick} disabled={disabled} />
    </div>
  );
}

function TypeIn({ c, onUpdate, actor }) {
  const [text, setText] = useState("");
  const [source, setSource] = useState("typed");
  const [samples, setSamples] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => { api.get("/samples").then(setSamples).catch(() => {}); }, []);

  async function save() {
    setError("");
    try {
      onUpdate(await api.put(`/consultations/${c.id}/transcript`, { text, source, actor }));
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="stack">
      {error && <div className="error">{error}</div>}
      <p className="muted">
        Type or paste the consultation, one speaker per line (e.g. "Doctor: ..." / "Patient: ...").
      </p>
      {samples.length > 0 && (
        <div className="row">
          <span className="muted">Demo transcripts (fictional):</span>
          {samples.map((s) => (
            <button key={s.id} className="chip" onClick={() => { setText(s.text); setSource("sample"); }}>{s.title}</button>
          ))}
        </div>
      )}
      <textarea rows={16} value={text} onChange={(e) => { setText(e.target.value); if (source === "sample") setSource("typed"); }} />
      <div><button className="btn primary" disabled={!text.trim()} onClick={save}>Save transcript</button></div>
    </div>
  );
}
