import React from 'react';
import { useJson } from '../lib/data';

export default function GlobalCoverage() {
  const { data } = useJson<any>('global_coverage.json');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <h2>Global Football Coverage 4.0</h2>
        <div className="dim" style={{ fontSize: 12 }}>{data?.honest_note}</div>
        <div style={{ marginTop: 10 }}><b>Matches by sport:</b> <span className="dim">{JSON.stringify(data?.matches_by_sport || {})}</span></div>
      </div>
      <div className="card card-pad">
        <div className="field-label">Africa Priority Check (Actual DB Matches)</div>
        {(data?.africa_priority_check || []).map((r: any, i: number) => (
          <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', fontSize: 13 }}>
            <span>{r.country}</span><span className="num gold">{r.matches_in_db}</span>
          </div>
        ))}
      </div>
      <div className="card card-pad">
        <div className="field-label">Competitions by Country</div>
        {(data?.competitions_by_country || []).map((r: any, i: number) => (
          <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '3px 0', fontSize: 12 }}>
            <span>{r.country}</span><span className="dim">{r.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
