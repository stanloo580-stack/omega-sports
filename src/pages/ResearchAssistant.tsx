import React, { useState } from 'react';
import { useJson } from '../lib/data';

export default function ResearchAssistant() {
  const { data } = useJson<any[]>('research_reports.json');
  const reports = data || [];
  const [sel, setSel] = useState<any>(null);
  const current = sel || reports[0] || null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <h2>AI Match Research Assistant 4.0</h2>
        <div className="dim" style={{ fontSize: 12 }}>Every report lists provider provenance, sample size, model vs market, evidence, counterarguments, missing info, and reject reasons.</div>
      </div>
      <div className="card card-pad">
        <select className="field" style={{ width: '100%' }} onChange={(e) => setSel(reports[Number(e.target.value)])}>
          {reports.map((r: any, i: number) => (
            <option key={i} value={i}>{r.home} v {r.away} ({r.ko?.slice(0,10)}) — {r.reject_reason || 'VALUE'}</option>
          ))}
        </select>
      </div>
      {current && (
        <div className="card card-pad">
          <h3>{current.home} v {current.away}</h3>
          <div className="dim" style={{ fontSize: 12 }}>Provider: {current.provider} · Sample: {current.sample_size} · Confidence: {current.confidence}</div>
          <div style={{ marginTop: 10 }}><b>Model Probabilities:</b> <span className="dim">{JSON.stringify(current.model_probs)}</span></div>
          <div style={{ marginTop: 8 }}><b>Value Pick:</b> {current.value_pick ? `${current.value_pick.selection} @ ${current.value_pick.book_odd} (EV +${current.value_pick.ev_pct}%)` : 'None (rejected / no price)'}</div>
          <div style={{ marginTop: 8 }}><b>Supporting Evidence:</b><ul>{(current.evidence || []).map((e: string, i: number) => <li key={i}>{e}</li>)}</ul></div>
          <div style={{ marginTop: 8 }}><b>Counterarguments:</b><ul>{(current.counterarguments || []).map((e: string, i: number) => <li key={i}>{e}</li>)}</ul></div>
          <div style={{ marginTop: 8 }}><b>Missing Info:</b><ul>{(current.missing_info || []).map((e: string, i: number) => <li key={i}>{e}</li>)}</ul></div>
          <div style={{ marginTop: 8, color: '#f87171' }}><b>Reject Reason:</b> {current.reject_reason || 'None (eligible)'}</div>
        </div>
      )}
    </div>
  );
}
