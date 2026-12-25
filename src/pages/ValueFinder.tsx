import React from 'react';
import { useJson } from '../lib/data';

export default function ValueFinder() {
  const { data } = useJson<any>('value_finder.json');
  const pos = data?.positive_value || [];
  const rej = data?.rejected_or_no_value || [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 10px', border: 'none' }}>
          <h2>Ω Value Finder 4.0</h2>
          <span className="pill dim">Positive: {pos.length} · Monitored/Rejected: {rej.length}</span>
        </div>
        <div className="dim" style={{ fontSize: 12 }}>
          Fair odds = 1 / model probability · Margin removed from 1X2/OU · Fractional Kelly 0.25× · Rejects low sample (&lt;10) or LOW confidence.
        </div>
      </div>

      <div className="card card-pad">
        <div className="field-label">Positive Expected Value Opportunities (+EV)</div>
        {pos.length === 0 && <div className="dim">No positive EV opportunities currently meet minimum evidence rules.</div>}
        {pos.slice(0, 80).map((r: any, i: number) => (
          <div key={i} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)', padding: '8px 0', display: 'flex', justifyContent: 'space-between', gap: 10 }}>
            <div>
              <b>{r.home} v {r.away}</b>
              <div className="dim" style={{ fontSize: 12 }}>
                {r.market} · Pick: <b style={{ color: '#2dd4bf' }}>{r.selection}</b> · Book odd {r.book_odd} (Fair {r.fair_odd}) · Margin {r.margin}%
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div className="gold num">+{r.ev_pct}% EV</div>
              <div className="dim" style={{ fontSize: 11 }}>Kelly {r.kelly_frac} · {r.confidence} (n={r.sample_size})</div>
            </div>
          </div>
        ))}
      </div>

      <div className="card card-pad">
        <div className="field-label">Rejected / No-Value (Discipline Log)</div>
        {rej.slice(0, 50).map((r: any, i: number) => (
          <div key={i} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)', padding: '6px 0', display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
            <span>{r.home} v {r.away} — {r.selection} ({r.market})</span>
            <span className="dim">EV {r.ev_pct}% · {r.reason}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
