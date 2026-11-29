import { useState } from "react";

const BAR = "#0b6e6e"; // single series -> one brand hue; text stays in text inks

/** Vertical bars over time, one series. Hover shows exact value. */
export function DailyBars({ data, label }) {
  const [hover, setHover] = useState(null);
  const W = 520, H = 180, pad = { l: 28, r: 8, t: 12, b: 26 };
  const max = Math.max(1, ...data.map((d) => d.count));
  const ticks = max <= 4 ? Array.from({ length: max + 1 }, (_, i) => i) : [0, Math.round(max / 2), max];
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  const step = iw / data.length, bw = Math.max(4, step - 2); // 2px surface gap
  const y = (v) => pad.t + ih - (v / max) * ih;

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="#e6ebf0" />
            <text x={pad.l - 6} y={y(t) + 4} textAnchor="end" className="axis">{t}</text>
          </g>
        ))}
        {data.map((d, i) => {
          const x = pad.l + i * step + 1, h = Math.max(0, pad.t + ih - y(d.count));
          return (
            <g key={d.date} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <rect x={pad.l + i * step} y={pad.t} width={step} height={ih} fill="transparent" />
              {h > 0 && <path d={roundTop(x, y(d.count), bw, h, Math.min(4, bw / 2, h))} fill={BAR} opacity={hover === null || hover === i ? 1 : 0.55} />}
              {i % 2 === (data.length - 1) % 2 && (
                <text x={x + bw / 2} y={H - 8} textAnchor="middle" className="axis">{d.date.slice(8)}</text>
              )}
            </g>
          );
        })}
      </svg>
      {hover !== null && (
        <div className="tooltip" style={{ left: `${((pad.l + hover * step + step / 2) / W) * 100}%` }}>
          <b>{data[hover].count}</b> consultation{data[hover].count === 1 ? "" : "s"}<br />
          <span className="muted">{data[hover].date}</span>
        </div>
      )}
    </div>
  );
}

function roundTop(x, y, w, h, r) {
  return `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`;
}

/** Horizontal bars for a status breakdown. Labels are direct, so no legend needed. */
export function StatusBars({ data, labels, order }) {
  const [hover, setHover] = useState(null);
  const rows = (order || Object.keys(data)).filter((k) => data[k]).map((k) => [k, data[k]]);
  const total = rows.reduce((s, [, v]) => s + v, 0);
  const max = Math.max(1, ...rows.map(([, v]) => v));
  if (!rows.length) return <p className="muted small">No data yet.</p>;
  return (
    <div className="hbars">
      {rows.map(([k, v]) => (
        <div key={k} className="hbar-row" onMouseEnter={() => setHover(k)} onMouseLeave={() => setHover(null)}
             title={`${labels[k] || k}: ${v} of ${total} (${Math.round((v / total) * 100)}%)`}>
          <span className="hbar-label">{labels[k] || k}</span>
          <span className="hbar-track">
            <span className="hbar-fill" style={{ width: `${(v / max) * 100}%`, background: BAR, opacity: hover === null || hover === k ? 1 : 0.55 }} />
          </span>
          <span className="hbar-value">{v}</span>
        </div>
      ))}
    </div>
  );
}
