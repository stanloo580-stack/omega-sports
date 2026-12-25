import { useMemo, useState } from 'react';
import { useJson } from '../lib/data';
import { fmtDateTime, pct, num } from '../lib/format';
import { usePrefs } from '../App';

type Row = {
  id: string;
  sport: string;
  home_name: string;
  away_name: string;
  kickoff_utc: string;
  status: string;
  home_score: number | null;
  away_score: number | null;
  competition_name: string | null;
  country: string | null;
  p_home: number | null;
  p_draw: number | null;
  p_away: number | null;
  exp_home: number | null;
  exp_away: number | null;
  confidence: string | null;
  p_over: number | null;
  p_under: number | null;
  line: number | null;
  sample_size: number | null;
  model_version: string | null;
  pred_status: string | null;
};

const TABS: [string, string][] = [
  ['basketball', 'Basketball'],
  ['icehockey', 'Ice hockey'],
];

export default function MultiSport() {
  const { tz } = usePrefs();
  const [sport, setSport] = useState('basketball');
  const [show, setShow] = useState<'upcoming' | 'results'>('upcoming');
  const { data, loading, error } = useJson<{ count: number; items: Row[] }>('multisport.json');

  const rows = useMemo(() => {
    const list = (data?.items || []).filter((r) => r.sport === sport);
    const upcoming = list.filter((r) => r.status !== 'FINISHED').sort((a, b) => a.kickoff_utc.localeCompare(b.kickoff_utc));
    const done = list.filter((r) => r.status === 'FINISHED').sort((a, b) => b.kickoff_utc.localeCompare(a.kickoff_utc));
    return (show === 'upcoming' ? upcoming : done).slice(0, 150);
  }, [data, sport, show]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
          <h2>Multi-sport board</h2>
        </div>
        <p className="dim" style={{ fontSize: 13, margin: '0 0 10px' }}>
          Basketball and ice hockey are modelled on their own scoring processes — a normal margin model for basketball
          and a Poisson goals model for hockey. No football formula is reused.
        </p>
        <div className="chip-row">
          {TABS.map(([k, label]) => (
            <button key={k} className={`chip ${sport === k ? 'on' : ''}`} onClick={() => setSport(k)}>
              {label}
            </button>
          ))}
          <span style={{ marginLeft: 'auto' }} />
          <button className={`chip ${show === 'upcoming' ? 'on' : ''}`} onClick={() => setShow('upcoming')}>
            Upcoming
          </button>
          <button className={`chip ${show === 'results' ? 'on' : ''}`} onClick={() => setShow('results')}>
            Results
          </button>
        </div>
      </div>

      {loading && <div className="card empty">Loading…</div>}
      {error && <div className="card empty">DATA UNAVAILABLE — {error}</div>}
      {!loading && !error && rows.length === 0 && (
        <div className="card empty">DATA UNAVAILABLE — no {sport} rows in the store yet.</div>
      )}

      {rows.length > 0 && (
        <div className="table-wrap">
          <table className="odds-table">
            <thead>
              <tr>
                <th>Kickoff</th>
                <th>Match</th>
                <th>Competition</th>
                <th>Score</th>
                <th>1</th>
                <th>X</th>
                <th>2</th>
                <th>Total</th>
                <th>Conf.</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="nowrap">{fmtDateTime(r.kickoff_utc, tz)}</td>
                  <td>
                    <strong>{r.home_name}</strong> <span className="dim">vs</span> <strong>{r.away_name}</strong>
                  </td>
                  <td className="dim">{r.competition_name || '—'}</td>
                  <td className="num">{r.home_score !== null ? `${r.home_score}–${r.away_score}` : '—'}</td>
                  <td className="num">{r.p_home !== null ? pct(r.p_home) : '—'}</td>
                  <td className="num">{r.p_draw !== null ? pct(r.p_draw) : '—'}</td>
                  <td className="num">{r.p_away !== null ? pct(r.p_away) : '—'}</td>
                  <td className="num">
                    {r.p_over !== null && r.line !== null ? `${num(r.line, 1)} · ${pct(r.p_over)}` : '—'}
                  </td>
                  <td>{r.confidence || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
