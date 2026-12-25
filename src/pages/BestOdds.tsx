import { useMemo, useState } from 'react';
import type { Edge } from '../lib/types';
import { useJson } from '../lib/data';
import { fmtDate, bookName, pct, selLabel } from '../lib/format';
import { usePrefs } from '../App';

type Calibration = {
  window_days: number;
  selections: number;
  matches: number;
  wins: number;
  hit_rate: number;
  stake: number;
  return: number;
  roi: number;
  brier_model: number;
  brier_market: number;
  edge_sample: number;
  note: string;
};

export default function BestOdds() {
  const { tz } = usePrefs();
  const { data: edges, loading } = useJson<Edge[]>('edgescan.json');
  const { data: cal } = useJson<Calibration>('calibration.json');
  const [market, setMarket] = useState('all');
  const [minEv, setMinEv] = useState('8');
  const [result, setResult] = useState('all');
  const [limit, setLimit] = useState(60);

  const filtered = useMemo(() => {
    if (!edges) return [];
    const min = Number(minEv) / 100;
    return edges.filter((e) => {
      if (e.ev < min) return false;
      if (market !== 'all' && e.market !== market) return false;
      if (result === 'won' && !e.won) return false;
      if (result === 'lost' && e.won) return false;
      return true;
    });
  }, [edges, minEv, market, result]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="grid g-4">
        <div className="card kpi">
          <div className="label">Priced selections scanned</div>
          <div className="value gold">{cal ? cal.selections.toLocaleString() : '—'}</div>
          <div className="foot">every selection, {cal?.window_days ?? 60}-day window</div>
        </div>
        <div className="card kpi">
          <div className="label">Hit rate</div>
          <div className="value">{cal ? pct(cal.hit_rate, 1) : '—'}</div>
          <div className="foot">{cal ? `${cal.wins.toLocaleString()} settled` : '—'}</div>
        </div>
        <div className="card kpi">
          <div className="label">Flat-stake ROI</div>
          <div className={`value ${cal && cal.roi >= 0 ? 'teal' : 'red'}`}>
            {cal ? `${cal.roi > 0 ? '+' : ''}${(cal.roi * 100).toFixed(2)}%` : '—'}
          </div>
          <div className="foot">best price, no filtering, no selection bias</div>
        </div>
        <div className="card kpi">
          <div className="label">Brier score</div>
          <div className="value">{cal ? cal.brier_model.toFixed(3) : '—'}</div>
          <div className="foot">
            market {cal ? cal.brier_market.toFixed(3) : '—'} · lower is better
          </div>
        </div>
      </div>

      <div className="card card-pad">
        <div className="grid g-4">
          <div>
            <label className="field-label">Market</label>
            <select className="field" value={market} onChange={(e) => setMarket(e.target.value)}>
              <option value="all">All markets</option>
              <option value="1X2">Match result</option>
              <option value="OU25">Total goals 2.5</option>
            </select>
          </div>
          <div>
            <label className="field-label">Minimum model edge</label>
            <select className="field" value={minEv} onChange={(e) => setMinEv(e.target.value)}>
              {['2', '5', '8', '10', '15', '20', '25'].map((v) => (
                <option key={v} value={v}>
                  {v}%+
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Outcome</label>
            <select className="field" value={result} onChange={(e) => setResult(e.target.value)}>
              <option value="all">All settled</option>
              <option value="won">Won</option>
              <option value="lost">Lost</option>
            </select>
          </div>
          <div style={{ display: 'flex', alignItems: 'flex-end', fontSize: 11.8 }} className="dim">
            {filtered.length.toLocaleString()} disagreements in view
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h2>💎 Best odds — where the model disagrees with the closing line</h2>
          <div className="right">
            <span className="pill gold">in-sample</span>
          </div>
        </div>
        {loading && <div className="empty">Scanning the price archive…</div>}
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Date</th>
                <th>Match</th>
                <th>Selection</th>
                <th className="right">Best price</th>
                <th>Book</th>
                <th className="right">Model</th>
                <th className="right">Implied</th>
                <th className="right">Edge</th>
                <th>Conf.</th>
                <th className="right">Result</th>
              </tr>
            </thead>
            <tbody>
              {filtered.slice(0, limit).map((e, i) => (
                <tr key={`${e.id}-${e.market}-${e.sel}-${i}`}>
                  <td className="dim nowrap">{fmtDate(e.ko, tz)}</td>
                  <td>
                    {e.h} <span className="dim">v</span> {e.a}
                  </td>
                  <td>
                    {e.label} · {selLabel(e.sel)}
                  </td>
                  <td className="right gold num">{e.odds.toFixed(2)}</td>
                  <td className="dim">{bookName(e.book)}</td>
                  <td className="right num">{pct(e.p, 1)}</td>
                  <td className="right dim num">{pct(e.implied, 1)}</td>
                  <td className="right teal num">+{pct(e.ev, 1)}</td>
                  <td className="dim">{e.conf.toLowerCase()}</td>
                  <td className="right">
                    <span className={e.won ? 'teal' : 'red'}>{e.won ? 'won' : 'lost'}</span>{' '}
                    <span className="dim num">{e.score}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length > limit && (
          <div style={{ padding: 14, textAlign: 'center' }}>
            <button className="btn gold" onClick={() => setLimit((l) => l + 60)}>
              Show more ({filtered.length - limit} remaining)
            </button>
          </div>
        )}
      </div>

      <div className="notice red">
        <b>The number that matters is the ROI card, not this table.</b> Across{' '}
        {cal?.selections.toLocaleString()} settled selections with no filtering, the model returns{' '}
        {cal ? `${(cal.roi * 100).toFixed(2)}%` : '—'} at best price — that is the honest, unbiased result. The table
        above only shows the matches where the model <i>disagreed</i> with the closing line, which is a selected
        sample and will always look better than reality. Disagreement is not proof of value, and nothing here is
        guaranteed.
      </div>
    </div>
  );
}
