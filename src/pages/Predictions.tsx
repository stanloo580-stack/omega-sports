import { useMemo, useState } from 'react';
import { useJson } from '../lib/data';
import { fmtDateTime, pct, num } from '../lib/format';
import { usePrefs } from '../App';

type Pred = {
  match_id: string;
  sport: string;
  model_version: string;
  generated_at: string;
  p_home: number;
  p_draw: number;
  p_away: number;
  exp_home: number;
  exp_away: number;
  p_over: number | null;
  p_under: number | null;
  line: number | null;
  confidence: string;
  sample_size: number;
  inputs: Record<string, any>;
  status: string;
  home_name: string;
  away_name: string;
  kickoff_utc: string;
  competition_name: string | null;
  country: string | null;
};

type Settled = {
  match_id: string;
  sport: string;
  p_home: number;
  p_draw: number;
  p_away: number;
  home_name: string;
  away_name: string;
  kickoff_utc: string;
  competition_name: string | null;
  home_score: number;
  away_score: number;
  outcome: string;
  correct_1x2: number;
  brier: number;
  log_loss: number;
  settled_at: string;
};

const SPORTS: [string, string][] = [
  ['all', 'All sports'],
  ['football', 'Football'],
  ['basketball', 'Basketball'],
  ['icehockey', 'Ice hockey'],
];

export default function Predictions() {
  const { tz } = usePrefs();
  const [sport, setSport] = useState('all');
  const [tab, setTab] = useState<'upcoming' | 'settled'>('upcoming');
  const [expanded, setExpanded] = useState<string | null>(null);
  const { data: preds, loading } = useJson<{ count: number; items: Pred[] }>('predictions.json');
  const { data: settled } = useJson<{ count: number; items: Settled[] }>('settled.json');

  const items = useMemo(() => {
    const list = preds?.items || [];
    const f = sport === 'all' ? list : list.filter((p) => p.sport === sport);
    return [...f].sort((a, b) => a.kickoff_utc.localeCompare(b.kickoff_utc)).slice(0, 200);
  }, [preds, sport]);

  const graded = useMemo(() => {
    const list = settled?.items || [];
    const f = sport === 'all' ? list : list.filter((p) => p.sport === sport);
    return f.slice(0, 200);
  }, [settled, sport]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
          <h2>Prediction record</h2>
        </div>
        <p className="dim" style={{ fontSize: 13, margin: '0 0 10px' }}>
          Every prediction below was written to the database before kickoff with the exact model inputs attached.
          When a reliable result arrives it is graded automatically.
        </p>
        <div className="chip-row">
          {SPORTS.map(([k, label]) => (
            <button key={k} className={`chip ${sport === k ? 'on' : ''}`} onClick={() => setSport(k)}>
              {label}
            </button>
          ))}
          <span style={{ marginLeft: 'auto' }} />
          <button className={`chip ${tab === 'upcoming' ? 'on' : ''}`} onClick={() => setTab('upcoming')}>
            Upcoming ({items.length})
          </button>
          <button className={`chip ${tab === 'settled' ? 'on' : ''}`} onClick={() => setTab('settled')}>
            Graded ({graded.length})
          </button>
        </div>
      </div>

      {loading && <div className="card empty">Loading stored predictions…</div>}

      {tab === 'upcoming' && (
        <div className="table-wrap">
          <table className="odds-table">
            <thead>
              <tr>
                <th>Kickoff</th>
                <th>Match</th>
                <th>Competition</th>
                <th>1</th>
                <th>X</th>
                <th>2</th>
                <th>Conf.</th>
                <th>Sample</th>
                <th>Model</th>
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <>
                  <tr
                    key={p.match_id}
                    style={{ cursor: 'pointer' }}
                    onClick={() => setExpanded(expanded === p.match_id ? null : p.match_id)}
                  >
                    <td className="nowrap">{fmtDateTime(p.kickoff_utc, tz)}</td>
                    <td>
                      <strong>{p.home_name}</strong> <span className="dim">vs</span> <strong>{p.away_name}</strong>
                    </td>
                    <td className="dim">{p.competition_name || '—'}</td>
                    <td className="num">{pct(p.p_home)}</td>
                    <td className="num">{pct(p.p_draw)}</td>
                    <td className="num">{pct(p.p_away)}</td>
                    <td>{p.confidence}</td>
                    <td className="num">{p.sample_size}</td>
                    <td className="dim mono" style={{ fontSize: 11 }}>
                      {p.model_version}
                    </td>
                  </tr>
                  {expanded === p.match_id && (
                    <tr key={p.match_id + '-x'}>
                      <td colSpan={9}>
                        <div className="card card-pad" style={{ margin: '6px 0' }}>
                          <div className="dim" style={{ fontSize: 12, marginBottom: 6 }}>
                            Stored inputs ({fmtDateTime(p.generated_at, tz)}) — expected goals {num(p.exp_home, 2)} –{' '}
                            {num(p.exp_away, 2)}
                            {p.inputs?.market ? ` · market consensus from ${p.inputs.market.books} books` : ' · no market price used'}
                          </div>
                          <pre className="mono" style={{ fontSize: 11, whiteSpace: 'pre-wrap', margin: 0 }}>
                            {JSON.stringify(p.inputs, null, 1)}
                          </pre>
                        </div>
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'settled' && (
        <div className="table-wrap">
          <table className="odds-table">
            <thead>
              <tr>
                <th>Kickoff</th>
                <th>Match</th>
                <th>Score</th>
                <th>Model</th>
                <th>Result</th>
                <th>Hit</th>
                <th>Brier</th>
              </tr>
            </thead>
            <tbody>
              {graded.map((p) => (
                <tr key={p.match_id}>
                  <td className="nowrap">{fmtDateTime(p.kickoff_utc, tz)}</td>
                  <td>
                    {p.home_name} vs {p.away_name}
                  </td>
                  <td className="num">
                    {p.home_score}–{p.away_score}
                  </td>
                  <td className="num">
                    {pct(p.p_home)} / {pct(p.p_draw)} / {pct(p.p_away)}
                  </td>
                  <td>{p.outcome}</td>
                  <td>{p.correct_1x2 ? '✓' : '✗'}</td>
                  <td className="num">{num(p.brier, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
