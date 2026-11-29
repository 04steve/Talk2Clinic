import { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../App.jsx";

export default function TranscriptStep({ c, onUpdate, actor }) {
  const { health } = useApp();
  const [text, setText] = useState(c.transcript_edited ?? c.transcript_original ?? "");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const current = c.transcript_edited ?? c.transcript_original ?? "";
  const dirty = text !== current;
  const lowConf = (c.transcript_segments || []).filter((s) => s.low_confidence);

  async function saveCorrections() {
    setBusy("save");
    setError("");
    try {
      onUpdate(await api.put(`/consultations/${c.id}/transcript`, { text, actor }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  async function generate() {
    setError("");
    try {
      if (dirty) {
        setBusy("save");
        await api.put(`/consultations/${c.id}/transcript`, { text, actor });
      }
      setBusy("draft");
      onUpdate(await api.post(`/consultations/${c.id}/draft`, { actor }));
    } catch (e) {
      setError(e.message);
      setBusy("");
    }
  }

  if (busy === "draft") {
    return (
      <div className="card center">
        <div className="spinner" />
        <p>Claude is drafting a structured note from the transcript...</p>
        <p className="muted">Every item will be linked to the words in the transcript that support it.</p>
      </div>
    );
  }

  return (
    <div className="card stack">
      {error && <div className="error">{error}</div>}
      <div className="muted">
        Source: <b>{c.transcript_source === "whisper" ? "speech-to-text" : c.transcript_source}</b>
        {c.transcript_edited && " · corrected by clinician (original kept)"}
      </div>

      {c.transcript_segments && (
        <details open={lowConf.length > 0}>
          <summary>Original machine transcript {lowConf.length > 0 && <span className="pill warn">{lowConf.length} unclear section(s)</span>}</summary>
          <div className="segments">
            {c.transcript_segments.map((s, i) => (
              <div key={i} className={s.low_confidence ? "seg low" : "seg"}>
                <code>{s.start.toFixed(1)}s</code> {s.text}
                {s.low_confidence && <span className="pill warn">check</span>}
              </div>
            ))}
          </div>
        </details>
      )}

      <label>
        Transcript (correct any errors before drafting the note)
        <textarea rows={18} value={text} onChange={(e) => setText(e.target.value)} />
      </label>

      <div className="row">
        <button className="btn" disabled={!dirty || !!busy} onClick={saveCorrections}>Save corrections</button>
        <button className="btn primary" disabled={!text.trim() || !!busy || !health?.claude} onClick={generate}>
          Generate draft note
        </button>
        {!health?.claude && <span className="muted">Claude is not configured on the server (set ANTHROPIC_API_KEY).</span>}
      </div>
    </div>
  );
}
