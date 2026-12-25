import React from 'react';
import { useJson } from '../lib/data';

export default function RiskIntel() {
  const { data } = useJson<any>('risk_intelligence.json');
  const noBet = data?.no_bet_decisions || [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <h2>Ω Risk Intelligence 4.0</h2>
        <div className="grid g-4" style={{ marginTop: 10 }}>
          <div className="card kpi"><div className="label">Bankroll</div><div className="value">{data?.bankroll_units ?? 1000}u</div><div className="foot">Fractional Kelly {data?.fractional_kelly_multiplier ?? 0.25}x</div></div>
          <div className="card kpi"><div className="label">Projected Exposure</div><div className="value gold">{data?.projected_exposure_pct ?? 0}%</div><div className="foot">Max single {data?.max_single_stake_pct ?? 2}%</div></div>
          <div className="card kpi"><div className="label">Max Drawdown</div><div className="value">{data?.max_drawdown_pct ?? 0}%</div></div>
          <div className="card kpi"><div className="label">No-Bet Rejections</div><div className="value teal">{noBet.length}</div></div>
        </div>
        <div className="dim" style={{ fontSize: 12, marginTop: 8 }}>{data?.correlated_bet_warning}</div>
      </div>
      <div className="card card-pad">
        <div className="field-label">Automatic No-Bet Decisions</div>
        {noBet.map((r: any, i: number) => (
          <div key={i} style={{ padding: '6px 0', borderBottom: '1px solid rgba(255,255,255,0.06)', fontSize: 12 }}>
            <b>{r.home} v {r.away}</b> — {r.selection} · {r.reason}
          </div>
        ))}
      </div>
    </div>
  );
}
