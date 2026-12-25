import { useMemo, useState } from 'react';
import type { Competition, OddsBookEntry } from '../lib/types';
import { useJson } from '../lib/data';
import { fmtDate, fmtTime, bookName, pct } from '../lib/format';
import { OddsBlocks } from './Match';
import { usePrefs } from '../App';

export default function OddsCentre({ comps }: { comps?: Competition[] | null }) {
  const { tz } = usePrefs();
  const { data: book, loading } = useJson<Record<string, OddsBookEntry>>('oddsbook.json');
  const [q, setQ] = useState('');
  const [comp, setComp] = useState('all');
  const [market, setMarket] = useState('all');
  const [bookFilter, setBookFilter] = useState('all');
  const [days, setDays] = useState('30');
  const [minOdds, setMinOdds] = useState('');
  const [maxOdds, setMaxOdds] = useState('');
  const [onlyMoved, setOnlyMoved] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [limit, setLimit] = useState(40);

  const entries = useMemo(() => (book ? Object.entries(book) : []), [book]);

  const books = useMemo(
    () => [...new Set(entries.flatMap(([, e]) => e.mk.flatMap((m) => m.selections.flatMap((s) => Object.keys(s.prices)))))].sort(),
    [entries],
  );

  const filtered = useMemo(() => {
    const now = Date.now();
    const term = q.trim().toLowerCase();
    return entries
      .filter(([, e]) => {
        if (days !== 'all' && now - new Date(e.ko).getTime() > Number(days) * 86400_000) return false;
        if (comp !== 'all' && e.c !== comp) return false;
        if (term && !`${e.h} ${e.a} ${e.cn}`.toLowerCase().includes(term)) return false;
        if (market !== 'all') {
          const mk = e.mk.find((m) => m.k === market);
          if (!mk) return false;
          if (bookFilter !== 'all' && !mk.selections.every((s) => s.prices[bookFilter])) return false;
          const prices = mk.selections.map((s) => s.best[1]);
          if (minOdds && Math.max(...prices) < Number(minOdds)) return false;
          if (maxOdds && Math.min(...prices) > Number(maxOdds)) return false;
        }
        if (onlyMoved) {
          const moved = e.mk.some((m) => m.selections.some((s) => (s.movement || []).some((mv) => Math.abs(mv.pct) >= 5)));
          if (!moved) return false;
        }
        return true;
      })
      .sort((a, b) => b[1].ko.localeCompare(a[1].ko));
  }, [entries, days, comp, q, market, bookFilter, minOdds, maxOdds, onlyMoved]);

  const stats = useMemo(() => {
    const trimmed = filtered.slice(0, 500);
    const spreads: number[] = [];
    let movedCount = 0;
    trimmed.forEach(([, e]) =>
      e.mk.forEach((m) => {
        m.selections.forEach((sel) => {
          const prices = Object.values(sel.prices);
          if (prices.length >= 2) {
            const lo = Math.min(...prices);
            const hi = Math.max(...prices);
            if (lo > 0) spreads.push(((hi - lo) / lo) * 100);
          }
        });
        if (m.selections.some((s) => (s.movement || []).some((mv) => Math.abs(mv.pct) >= 5))) movedCount++;
      }),
    );
    const avgSpread = spreads.length ? spreads.reduce((a, b) => a + b, 0) / spreads.length : 0;
    return { avgSpread, movedCount, markets: trimmed.reduce((n, [, e]) => n + e.mk.length, 0) };
  }, [filtered]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="grid g-4">
        <div className="card kpi">
          <div className="label">Priced matches</div>
          <div className="value gold">{filtered.length.toLocaleString()}</div>
          <div className="foot">genuine quotes only</div>
        </div>
        <div className="card kpi">
          <div className="label">Market rows in view</div>
          <div className="value">{stats.markets.toLocaleString()}</div>
          <div className="foot">1X2 · totals · handicap</div>
        </div>
        <div className="card kpi">
          <div className="label">Avg price dispersion</div>
          <div className="value teal">{stats.avgSpread.toFixed(1)}%</div>
          <div className="foot">best vs worst book, same selection</div>
        </div>
        <div className="card kpi">
          <div className="label">Markets that moved ≥5%</div>
          <div className="value">{stats.movedCount.toLocaleString()}</div>
          <div className="foot">opening → closing</div>
        </div>
      </div>

      <div className="card card-pad">
        <div className="grid g-4">
          <div>
            <label className="field-label">Search</label>
            <input className="field" placeholder="Team or competition" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div>
            <label className="field-label">Competition</label>
            <select className="field" value={comp} onChange={(e) => setComp(e.target.value)}>
              <option value="all">All</option>
              {(comps || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.country} — {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Market</label>
            <select className="field" value={market} onChange={(e) => setMarket(e.target.value)}>
              <option value="all">All markets</option>
              <option value="1X2">Match result</option>
              <option value="OU25">Total goals 2.5</option>
              <option value="AH">Asian handicap</option>
            </select>
          </div>
          <div>
            <label className="field-label">Bookmaker present</label>
            <select className="field" value={bookFilter} onChange={(e) => setBookFilter(e.target.value)}>
              <option value="all">Any book</option>
              {books.map((b) => (
                <option key={b} value={b}>
                  {bookName(b)}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="grid g-4" style={{ marginTop: 10 }}>
          <div>
            <label className="field-label">Window</label>
            <select className="field" value={days} onChange={(e) => setDays(e.target.value)}>
              <option value="7">Last 7 days</option>
              <option value="14">Last 14 days</option>
              <option value="30">Last 30 days</option>
              <option value="60">Last 60 days</option>
              <option value="all">All</option>
            </select>
          </div>
          <div>
            <label className="field-label">Min best price</label>
            <input className="field" type="number" step="0.05" value={minOdds} onChange={(e) => setMinOdds(e.target.value)} placeholder="e.g. 1.5" />
          </div>
          <div>
            <label className="field-label">Max best price</label>
            <input className="field" type="number" step="0.05" value={maxOdds} onChange={(e) => setMaxOdds(e.target.value)} placeholder="e.g. 4" />
          </div>
          <div style={{ display: 'flex', alignItems: 'flex-end' }}>
            <button className={`chip ${onlyMoved ? 'on' : ''}`} onClick={() => setOnlyMoved((v) => !v)}>
              Only markets that moved
            </button>
          </div>
        </div>
      </div>

      {loading && <div className="card empty">Loading the price archive…</div>}

      <div className="card">
        <div className="card-head">
          <h2>Odds comparison</h2>
          <div className="right">
            <span className="pill dim">{filtered.length} matches</span>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Kick-off</th>
                <th>Match</th>
                <th>Competition</th>
                <th className="right">Markets</th>
                <th className="right">Best 1X2</th>
                <th className="right">Books</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {filtered.slice(0, limit).map(([id, e]) => {
                const one = e.mk.find((m) => m.k === '1X2');
                return (
                  <tr key={id} style={{ cursor: 'pointer' }} onClick={() => setOpen(open === id ? null : id)}>
                    <td className="nowrap dim">
                      {fmtDate(e.ko, tz)} {fmtTime(e.ko, tz)}
                    </td>
                    <td>
                      {e.h} <span className="dim">v</span> {e.a}
                      {e.hg !== null && (
                        <span className="pill dim" style={{ marginLeft: 8 }}>
                          {e.hg}–{e.ag}
                        </span>
                      )}
                    </td>
                    <td className="dim">{e.cn}</td>
                    <td className="right num">{e.mk.length}</td>
                    <td className="right num gold">
                      {one ? one.selections.map((s) => s.best[1].toFixed(2)).join(' / ') : '—'}
                    </td>
                    <td className="right dim num">{one ? new Set(one.selections.flatMap((s) => Object.keys(s.prices))).size : '—'}</td>
                    <td className="right dim">{open === id ? '▾' : '▸'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {open && book?.[open] && (
          <div style={{ padding: 16, borderTop: '1px solid var(--line)' }}>
            <div className="card-head" style={{ padding: '0 0 10px', border: 'none' }}>
              <h2>
                {book[open].h} v {book[open].a}
              </h2>
              <div className="right">
                <span className="pill gold">{book[open].cn}</span>
                <span className="pill dim">
                  {book[open].hg}–{book[open].ag}
                </span>
              </div>
            </div>
            <OddsBlocks mk={book[open].mk} />
          </div>
        )}
        {filtered.length > limit && (
          <div style={{ padding: 14, textAlign: 'center' }}>
            <button className="btn gold" onClick={() => setLimit((l) => l + 40)}>
              Show more ({filtered.length - limit} remaining)
            </button>
          </div>
        )}
      </div>

      <div className="notice">
        The comparison covers <b>match result</b>, <b>total goals 2.5</b> and the <b>main Asian handicap line</b> —
        the only markets the connected free feeds actually price. BTTS, correct score, half-time, corners, cards and
        player props are registered in the terminal but greyed out until a provider key is added; they are never
        filled with invented numbers. Price dispersion is measured per selection (best quote vs worst quote at the same book set), so it reflects genuine disagreement between books.
      </div>
    </div>
  );
}
