import { useMemo, useState } from 'react';
import type { Competition, Streak } from '../lib/types';
import { useJson } from '../lib/data';

export default function Streaks({ comps }: { comps?: Competition[] | null; go: (p: string) => void }) {
  const { data: streaks, loading } = useJson<Streak[]>('streaks.json');
  const [market, setMarket] = useState('all');
  const [venue, setVenue] = useState('all');
  const [minLen, setMinLen] = useState('8');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState<string | null>(null);
  const [limit, setLimit] = useState(50);
  const [activeOnly, setActiveOnly] = useState(true);

  const markets = useMemo(() => {
    const map = new Map<string, string>();
    (streaks || []).forEach((s) => map.set(s.m, s.ml));
    return [...map.entries()];
  }, [streaks]);

  const filtered = useMemo(() => {
    if (!streaks) return [];
    const min = Number(minLen);
    const term = q.trim().toLowerCase();
    return streaks.filter((s) => {
      if (s.l < min) return false;
      if (activeOnly) {
        const age = (Date.now() - new Date(`${s.last}T00:00:00Z`).getTime()) / 86400_000;
        if (age > 45) return false;
      }
      if (market !== 'all' && s.m !== market) return false;
      if (venue !== 'all' && s.v !== venue) return false;
      if (term && !`${s.t} ${s.ml}`.toLowerCase().includes(term)) return false;
      return true;
    });
  }, [streaks, minLen, market, venue, q, activeOnly]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="grid g-4">
          <div>
            <label className="field-label">Market</label>
            <select className="field" value={market} onChange={(e) => setMarket(e.target.value)}>
              <option value="all">All markets</option>
              {markets.map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Venue</label>
            <select className="field" value={venue} onChange={(e) => setVenue(e.target.value)}>
              <option value="all">Any</option>
              <option value="ALL">Overall</option>
              <option value="HOME">Home only</option>
              <option value="AWAY">Away only</option>
            </select>
          </div>
          <div>
            <label className="field-label">Minimum run</label>
            <select className="field" value={minLen} onChange={(e) => setMinLen(e.target.value)}>
              {['6', '8', '10', '12', '15', '20'].map((v) => (
                <option key={v} value={v}>
                  {v}+ matches
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Team</label>
            <input className="field" placeholder="Filter by team" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
        </div>
        <div className="chip-row" style={{ marginTop: 12 }}>
          <button className={`chip ${activeOnly ? 'on' : ''}`} onClick={() => setActiveOnly((v) => !v)}>
            Active in the last 45 days
          </button>
          <span className="dim" style={{ fontSize: 11.5 }}>
            Runs are built from consecutive matches in the stored archive; older seasons with gaps are excluded by
            this filter.
          </span>
        </div>
        <div className="dim" style={{ fontSize: 12, marginTop: 10 }}>
          {filtered.length.toLocaleString()} verified runs · every run is recomputed from stored results, newest first
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h2>🏆 Longest streaks</h2>
        </div>
        {loading && <div className="empty">Recomputing runs…</div>}
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Team</th>
                <th>Run</th>
                <th>Venue</th>
                <th className="right">Length</th>
                <th className="right">Sample</th>
                <th>Started</th>
                <th>Last verified</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {filtered.slice(0, limit).map((s) => {
                const key = `${s.tn}|${s.m}|${s.v}`;
                return (
                  <>
                    <tr key={key} style={{ cursor: 'pointer' }} onClick={() => setOpen(open === key ? null : key)}>
                      <td>{s.t}</td>
                      <td>{s.ml}</td>
                      <td className="dim">{s.v}</td>
                      <td className="right gold num">{s.l}</td>
                      <td className="right dim num">{s.n}</td>
                      <td className="dim">{s.start}</td>
                      <td className="dim">{s.last}</td>
                      <td className="right dim">{open === key ? '▾' : '▸'}</td>
                    </tr>
                    {open === key && (
                      <tr key={`${key}-detail`}>
                        <td colSpan={8} style={{ background: 'rgba(255,255,255,0.015)' }}>
                          <div className="chip-row">
                            {s.e.map((e, i) => (
                              <span className="pill" key={i}>
                                {e.d} · {e.opp} ({e.v}) {e.s} · {e.c}
                              </span>
                            ))}
                          </div>
                        </td>
                      </tr>
                    )}
                  </>
                );
              })}
            </tbody>
          </table>
        </div>
        {filtered.length > limit && (
          <div style={{ padding: 14, textAlign: 'center' }}>
            <button className="btn gold" onClick={() => setLimit((l) => l + 50)}>
              Show more ({filtered.length - limit} remaining)
            </button>
          </div>
        )}
      </div>

      <div className="notice">
        Streaks are counted from the newest match backwards and stop at the first failure. They are descriptive, not
        predictive — a 20-match “over 0.5” run does not make the next match more likely to produce a goal.
      </div>
    </div>
  );
}
