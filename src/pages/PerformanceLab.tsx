import React from 'react';
import { useJson } from '../lib/data';

export default function PerformanceLab() {
  const { data } = useJson<any>('performance_lab.json');
  const s = data?.summary || {};
  const cal = data?.calibration || [];
  const comps = data?.by_competition || [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 8px', border: 'none' }}>
          <h2>Ω Performance Lab 4.0</h2>
          <span className="pill dim">Chronological OOS Validation</span>
        </div>
        <div className="grid g-4">
          <div className="card kpi"><div className="label">Hit Rate (1X2)</div><div className="value gold">{s.hit_rate_pct ?? '—'}%</div><div className="foot">95% CI {s.hit_rate_ci_95?.join('% – ')}%</div></div>
          <div className="card kpi"><div className="label">Brier Score</div><div className="value">{s.brier_score ?? '—'}</div><div className="foot">Log loss {s.log_loss ?? '—'}</div></div>
          <div className="card kpi"><div className="label">Priced Subset ROI</div><div className="value teal">{s.roi_pct_priced_subset ?? 0}%</div><div className="foot">{s.priced_bets_n ?? 0} priced bets</div></div>
          <div className="card kpi"><div className="label">Max Drawdown</div><div className="value">{s.max_drawdown_pct ?? 0}%</div><div className="foot">Flat 1u stake</div></div>
        </div>
        <div className="dim" style={{ fontSize: 11, marginTop: 8 }}>{s.note}</div>
      </div>

      <div className="card card-pad">
        <div className="field-label">Calibration Bins</div>
        {cal.map((b: any, i: number) => (
          <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', fontSize: 12 }}>
            <span>Pred {b.bin}</span>
            <span className="dim">n={b.n} · Avg Pred {b.avg_pred_pct}% · Actual {b.actual_hit_pct}%</span>
          </div>
        ))}
      </div>

      <div className="card card-pad">
        <div className="field-label">By Competition (Top 30)</div>
        {comps.map((c: any, i: number) => (
          <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', fontSize: 12 }}>
            <span>{c.competition}</span>
            <span className="dim">n={c.n} · Hit {c.hit_rate_pct}% · PnL {c.pnl_units}u</span>
          </div>
        ))}
      </div>
    </div>
  );
}
