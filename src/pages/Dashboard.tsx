import { useMemo } from 'react';
import type { Competition, Fixture, Meta, Streak } from '../lib/types';
import type { Edge } from '../lib/types';
import { useJson } from '../lib/data';
import { fmtTime, fmtDate, pct, relTime, countdown, BOOK_NAMES } from '../lib/format';

import { ProbBar } from '../components/FixtureRow';
import { usePrefs } from '../App';

type Props = {
  meta: Meta | null;
  fixtures?: Fixture[] | null;
  comps?: Competition[] | null;
  go: (p: string) => void;
};

export default function Dashboard({ meta, fixtures, comps, go }: Props) {
  const { tz, saved, favourites } = usePrefs();
  const today = fmtDate(new Date().toISOString(), tz);
  const { data: streaks } = useJson<Streak[]>('streaks.json');
  const { data: edges } = useJson<Edge[]>('edgescan.json');

  const next = useMemo(() => {
    if (!fixtures) return [];
    const now = Date.now();
    return [...fixtures]
      .filter((f) => new Date(f.ko).getTime() > now - 3600_000 || fmtDate(f.ko, tz) === today)
      .sort((a, b) => a.ko.localeCompare(b.ko))
      .slice(0, 8);
  }, [fixtures]);

  const continents = useMemo(() => {
    if (!comps) return [];
    const map = new Map<string, { comps: number; upcoming: number }>();
    comps.forEach((c) => {
      const cur = map.get(c.continent) || { comps: 0, upcoming: 0 };
      map.set(c.continent, { comps: cur.comps + 1, upcoming: cur.upcoming + c.upcoming });
    });
    return [...map.entries()].sort((a, b) => b[1].upcoming - a[1].upcoming);
  }, [comps]);

  const topStreaks = useMemo(() => (streaks ? streaks.slice(0, 6) : []), [streaks]);
  const topEdges = useMemo(() => (edges ? edges.slice(0, 5) : []), [edges]);
  const watchlist = useMemo(() => (fixtures ? fixtures.filter((f) => saved.includes(f.id)).slice(0, 5) : []), [fixtures, saved]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="grid g-4">
        <div className="card kpi">
          <div className="label">Global fixtures</div>
          <div className="value gold">{meta ? meta.counts.fixtures.toLocaleString() : '—'}</div>
          <div className="foot">
            {meta ? `${meta.counts.competitions} competitions · ${meta.coverage.countries} countries` : 'loading'}
          </div>
        </div>
        <div className="card kpi">
          <div className="label">Results archive</div>
          <div className="value">{meta ? meta.counts.finished.toLocaleString() : '—'}</div>
          <div className="foot">{meta ? `${meta.counts.teams.toLocaleString()} teams tracked` : 'loading'}</div>
        </div>
        <div className="card kpi">
          <div className="label">Verified streaks</div>
          <div className="value teal">{meta ? meta.counts.streaks.toLocaleString() : '—'}</div>
          <div className="foot">recomputed from every stored result</div>
        </div>
        <div className="card kpi">
          <div className="label">Priced matches (60d)</div>
          <div className="value">{meta ? (meta.counts.pricedHistory || 0).toLocaleString() : '—'}</div>
          <div className="foot">
            {meta ? `${meta.coverage.bookmakers.length} bookmakers · ${meta.feeds.ok}/${meta.feeds.total} feeds ok` : 'loading'}
          </div>
        </div>
      </div>

      <div className="split-3">
        <div className="card">
          <div className="card-head">
            <h2>Next kick-offs</h2>
            <div className="right">
              <button className="btn ghost" onClick={() => go('fixtures')}>
                All fixtures →
              </button>
            </div>
          </div>
          <div className="fixture-list">
            {next.length === 0 && <div className="empty">Loading the fixture calendar…</div>}
            {next.map((f) => (
              <div
                key={f.id}
                className="fx-row"
                style={{ gridTemplateColumns: '64px minmax(0,1fr) 150px' }}
                onClick={() => go(`match/${encodeURIComponent(f.id)}`)}
              >
                <div className="fx-time">
                  <b>{fmtTime(f.ko, tz)}</b>
                  <span>{fmtDate(f.ko, tz)}</span>
                </div>
                <div className="fx-teams">
                  <div className="team">
                    <span className="truncate">
                      {f.h} <span className="dim">v</span> {f.a}
                    </span>
                  </div>
                  <div className="meta">
                    <span>
                      {f.cn} · {f.co}
                    </span>
                    <span className="dim">in {countdown(f.ko)}</span>
                  </div>
                </div>
                <div className="fx-prob">
                  <ProbBar h={(f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).h} d={(f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).d} a={(f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).a} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="card card-pad">
            <div className="label" style={{ fontSize: 10.5, letterSpacing: '0.14em', textTransform: 'uppercase', color: 'var(--muted-2)' }}>
              Coverage by continent
            </div>
            <div style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 9 }}>
              {continents.map(([name, v]) => (
                <div key={name}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.3 }}>
                    <span>{name}</span>
                    <span className="dim num">{v.upcoming} upcoming</span>
                  </div>
                  <div className="prob-track" style={{ marginTop: 4 }}>
                    <i
                      className="bar-gold"
                      style={{ width: `${Math.min(100, (v.upcoming / Math.max(1, continents[0][1].upcoming)) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
              {continents.length === 0 && <div className="dim">loading…</div>}
            </div>
          </div>

          <div className="card card-pad">
            <div className="label" style={{ fontSize: 10.5, letterSpacing: '0.14em', textTransform: 'uppercase', color: 'var(--muted-2)' }}>
              Bookmakers in the feed
            </div>
            <div className="chip-row" style={{ marginTop: 10 }}>
              {meta?.coverage.bookmakers.map((b) => (
                <span key={b} className="pill teal">
                  {BOOK_NAMES[b] || b}
                </span>
              ))}
              {!meta && <span className="dim">loading…</span>}
            </div>
            <div style={{ fontSize: 11.3, color: 'var(--muted-2)', marginTop: 10 }}>
              Every price shown comes from the provider feed — none are generated or estimated.
            </div>
          </div>
        </div>
      </div>

      <div className="grid g-3">
        <div className="card">
          <div className="card-head">
            <h2>Longest verified streaks</h2>
            <div className="right">
              <button className="btn ghost" onClick={() => go('streaks')}>
                View all →
              </button>
            </div>
          </div>
          <div style={{ padding: '6px 4px' }}>
            <table className="data">
              <tbody>
                {topStreaks.map((s, i) => (
                  <tr key={i}>
                    <td className="truncate" style={{ maxWidth: 130 }}>
                      {s.t}
                    </td>
                    <td className="dim" style={{ fontSize: 11.5 }}>
                      {s.ml.replace('Consecutive ', '')}
                    </td>
                    <td className="right gold num">{s.l}</td>
                  </tr>
                ))}
                {topStreaks.length === 0 && (
                  <tr>
                    <td className="dim">loading…</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Market edges · 60d</h2>
            <div className="right">
              <button className="btn ghost" onClick={() => go('value')}>
                View all →
              </button>
            </div>
          </div>
          <div style={{ padding: '6px 4px' }}>
            <table className="data">
              <tbody>
                {topEdges.map((e, i) => (
                  <tr key={i}>
                    <td className="truncate" style={{ maxWidth: 150 }}>
                      {e.h} v {e.a}
                    </td>
                    <td className="dim" style={{ fontSize: 11.5 }}>
                      {e.label}
                    </td>
                    <td className="right">
                      <span className={e.won ? 'teal' : 'red'}>{e.won ? 'won' : 'lost'}</span>{' '}
                      <span className="num gold">{e.odds != null ? e.odds.toFixed(2) : '—'}</span>
                    </td>
                  </tr>
                ))}
                {topEdges.length === 0 && (
                  <tr>
                    <td className="dim">loading…</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Watchlist</h2>
            <div className="right">
              <span className="pill dim">{watchlist.length}</span>
            </div>
          </div>
          <div className="fixture-list">
            {watchlist.length === 0 && (
              <div className="empty" style={{ padding: '26px 14px' }}>
                <b>Nothing saved yet</b>
                Tap ☆ save on any fixture to pin it here.
              </div>
            )}
            {watchlist.map((f) => (
              <div
                key={f.id}
                className="fx-row"
                style={{ gridTemplateColumns: 'minmax(0,1fr) auto', padding: '10px 14px' }}
                onClick={() => go(`match/${encodeURIComponent(f.id)}`)}
              >
                <div className="truncate" style={{ fontSize: 12.5 }}>
                  {f.h} v {f.a}
                  <div className="dim" style={{ fontSize: 10.5 }}>
                    {f.cn} · {fmtDate(f.ko, tz)} {fmtTime(f.ko, tz)}
                  </div>
                </div>
                <div className="right num dim" style={{ fontSize: 11.5 }}>
                  {pct(Math.max((f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).h, (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).d, (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).a), 0)}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="notice">
        <b style={{ color: 'var(--gold)' }}>Data integrity</b> — {meta ? relTime(meta.generatedAt) : '…'} since last sync.
        {favourites.length > 0 && ` Tracking ${favourites.length} favourite team${favourites.length > 1 ? 's' : ''}.`}{' '}
        Live scores and the BTTS / correct-score / corners / cards / player markets need a free provider key — see{' '}
        <a style={{ color: 'var(--gold)', textDecoration: 'underline' }} onClick={() => go('coverage')}>
          Data &amp; providers
        </a>
        . Nothing is simulated in their place.
      </div>
    </div>
  );
}
