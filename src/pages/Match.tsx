import { useMemo, useState } from 'react';
import type { Competition, Fixture, MarketBlock, OddsBookEntry, ResultRow, Streak, TeamProfile } from '../lib/types';
import { useJson } from '../lib/data';
import { fmtDate, fmtTime, pct, countdown, bookName, selLabel, num } from '../lib/format';
import { ConfPill, ProbBar, StatusPill } from '../components/FixtureRow';
import { usePrefs } from '../App';

type Props = {
  id: string;
  fixtures?: Fixture[] | null;
  comps?: Competition[] | null;
  go: (p: string) => void;
};

const TABS = ['Model', 'Odds & markets', 'Form & H2H', 'Streaks'] as const;

export default function Match({
 id, fixtures }: Props) {
  const _match = (fixtures || []).find((x) => x.id === id) as any;
  const _sport = _match?.sp || (_match?.c?.includes('basketball') ? 'basketball' : _match?.c?.includes('icehockey') ? 'icehockey' : '');
  const isBasketball = _sport === 'basketball';
  const isFootball = !_sport || _sport === 'football';

  const { tz, favourites, toggleFavourite } = usePrefs();
  const [tab, setTab] = useState<(typeof TABS)[number]>('Model');

  const fx = useMemo(() => fixtures?.find((f) => f.id === id), [fixtures, id]);
  const { data: results } = useJson<ResultRow[]>('results.json');
  const { data: teams } = useJson<Record<string, TeamProfile>>('teams.json');
  const { data: streaks } = useJson<Streak[]>('streaks.json');
  const { data: oddsBook } = useJson<Record<string, OddsBookEntry>>('oddsbook.json');
  const { data: oddsIndex } = useJson<Record<string, MarketBlock[]>>('odds.json');

  const teamKey = (name: string) =>
    name.toLowerCase().replace(/[^a-z0-9 ]/g, '').replace(/\b(fc|cf|sc|afc|ac|as|cd|ud|sv|club|the)\b/g, '').replace(/\s+/g, ' ').trim();

  const hk = fx ? teamKey(fx.h) : '';
  const ak = fx ? teamKey(fx.a) : '';

  const h2h = useMemo(() => {
    if (!results || !fx) return [];
    const h = teamKey(fx.h);
    const a = teamKey(fx.a);
    return results
      .filter((r) => {
        const rh = teamKey(r.h);
        const ra = teamKey(r.a);
        return (rh === h && ra === a) || (rh === a && ra === h);
      })
      .slice(0, 8);
  }, [results, fx]);

  const recent = (key: string) => {
    if (!results) return [];
    return results.filter((r) => teamKey(r.h) === key || teamKey(r.a) === key).slice(0, 10);
  };

  const odds: OddsBookEntry | undefined = fx
    ? oddsBook?.[fx.id] ??
      (oddsIndex?.[fx.id]
        ? {
            ko: fx.ko, c: fx.c, cn: fx.cn, co: fx.co, h: fx.h, a: fx.a,
            hg: fx.hg, ag: fx.ag, mk: oddsIndex[fx.id],
          }
        : undefined)
    : undefined;

  if (!fx) {
    return (
      <div className="card empty">
        <b>Fixture not found</b>
        It may have moved out of the current window, or the link is incomplete.
        <div style={{ marginTop: 12 }}>
          <a className="btn" onClick={() => (window.location.hash = '#/fixtures')}>
            Back to fixtures
          </a>
        </div>
      </div>
    );
  }

  const m = fx.mdl;
  const isFav = favourites.includes(fx.hn);

  const probs = [
    { label: 'Home win', v: m.p.h, cls: 'bar-gold' },
    { label: 'Draw', v: m.p.d, cls: 'bar-teal' },
    { label: 'Away win', v: m.p.a, cls: 'bar-red' },
  ];

  const overKeys = ['0.5', '1.5', '2.5', '3.5', '4.5', '5.5'];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="match-hero">
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 14, flexWrap: 'wrap' }}>
          <span className="pill gold">{fx.cn}</span>
          <span className="pill">{fx.co}</span>
          <span className="pill">{fx.ct}</span>
          <StatusPill st={fx.st} />
          {fx.has_odds && <span className="pill teal">{odds ? `${odds.mk.length} priced markets` : 'prices on file'}</span>}
          <button
            className="btn ghost"
            style={{ marginLeft: 'auto', fontSize: 11.5 }}
            onClick={() => toggleFavourite(isFav ? fx.hn : fx.hn)}
          >
            {isFav ? '★ Favourited' : '☆ Favourite'}
          </button>
        </div>
        <div className="match-teams">
          <div className="side">
            <div className="name">{fx.h}</div>
            <div className="dim" style={{ fontSize: 11 }}>
              home
            </div>
          </div>
          <div style={{ textAlign: 'center' }}>
            {fx.hg !== null && fx.ag !== null ? (
              <div className="score">
                {fx.hg} – {fx.ag}
              </div>
            ) : (
              <>
                <div className="vs">kick-off</div>
                <div className="score" style={{ fontSize: 22 }}>
                  {fmtTime(fx.ko, tz)}
                </div>
                <div className="dim" style={{ fontSize: 11.5 }}>
                  {fmtDate(fx.ko, tz)} · {countdown(fx.ko)}
                </div>
              </>
            )}
          </div>
          <div className="side">
            <div className="name">{fx.a}</div>
            <div className="dim" style={{ fontSize: 11 }}>
              away
            </div>
          </div>
        </div>
        <div style={{ marginTop: 18, maxWidth: 520, marginInline: 'auto' }}>
          <ProbBar h={m.p.h} d={m.p.d} a={m.p.a} />
        </div>
      </div>

      <div id="omega-back-btn" style={{ marginBottom: 10 }}>
        <button
          onClick={() => {
            try {
              if (fx?.id) sessionStorage.setItem('omega_last_fixture_id', String(fx.id));
              sessionStorage.removeItem('omega_scrolled_to_fx');
            } catch {}
            window.location.hash = '#/fixtures';
          }}
          style={{
            background: 'transparent',
            border: '1px solid rgba(255,255,255,0.18)',
            color: '#fff',
            borderRadius: 999,
            padding: '6px 14px',
            fontSize: 13,
            cursor: 'pointer'
          }}
        >
          ← Back
        </button>
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button key={t} className={`tab ${tab === t ? 'active' : ''}`} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>

      {tab === 'Model' && (
        <div className="split-3">
          <div className={isFootball ? 'model-cards' : 'model-cards hide-football'} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="card card-pad">
              <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
                <h2>Match result probabilities</h2>
                <div className="right">
                  <ConfPill conf={m.conf} />
                  <span className="pill dim">n={m.sample}</span>
                </div>
              </div>
              {probs.map((p) => (
                <div className="prob-row" key={p.label}>
                  <span className="dim">{p.label}</span>
                  <div className="prob-track">
                    <i className={p.cls} style={{ width: `${p.v * 100}%` }} />
                  </div>
                  <span className="num right">{pct(p.v)}</span>
                </div>
              ))}
              <div style={{ display: 'flex', gap: 16, marginTop: 14, fontSize: 12 }} className="dim">
                {isFootball && <span>Double chance 1X {pct(m.p.h + m.p.d, 0)}</span>}
                {isFootball && <span>X2 {pct(m.p.d + m.p.a, 0)}</span>}
                {isFootball && <span>12 {pct(m.p.h + m.p.a, 0)}</span>}
                {isFootball && <span>DNB home {pct(m.p.h / Math.max(0.001, m.p.h + m.p.a), 0)}</span>}
              </div>
            </div>

            <div className="card card-pad">
              <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
                <h2>Goals &amp; both teams to score</h2>
              </div>
              <table className="data">
                <thead>
                  <tr>
                    <th>Market</th>
                    <th className="right">Over</th>
                    <th className="right">Under</th>
                  </tr>
                </thead>
                <tbody>
                  {overKeys.map((k) => {
                    const o = m.p?.over?.[k] ?? null;
                    return (
                      <tr key={k}>
                        <td>Total goals {k}</td>
                        <td className="right num teal">{pct(o, 1)}</td>
                        <td className="right num">{o === null ? '—' : pct(1 - o, 1)}</td>
                      </tr>
                    );
                  })}
                  <tr>
                    <td>Both teams to score</td>
                    <td className="right num teal">{pct(m.p.btts, 1)}</td>
                    <td className="right num">{pct(1 - m.p.btts, 1)}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="card card-pad">
              <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
                <h2>Correct score (top model outcomes)</h2>
              </div>
              <div className="chip-row">
                {m.cs.map(([score, p]) => (
                  <span key={score} className="pill gold">
                    {score} · {pct(p, 1)}
                  </span>
                ))}
              </div>
              <div style={{ marginTop: 14 }}>
                <div className="field-label">Winning margin</div>
                <div className="chip-row">
                  {Object.entries(m.margins || {})
                    .sort((a, b) => Number(a[0]) - Number(b[0]))
                    .map(([k, v]) => (
                      <span key={k} className="pill">
                        {Number(k) > 0 ? `home by ${k}` : `away by ${Math.abs(Number(k))}`} · {pct(v, 1)}
                      </span>
                    ))}
                </div>
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className={`card card-pad ${isFootball ? "" : "hide-card"}`}>
              <div className="field-label">Expected goals</div>
              <div style={{ display: 'flex', gap: 20, marginTop: 6 }}>
                <div>
                  <div style={{ fontSize: 26, fontWeight: 600 }} className="gold num">
                    {num(m.lh, 2)}
                  </div>
                  <div className="dim" style={{ fontSize: 11 }}>
                    {fx.h}
                  </div>
                </div>
                <div>
                  <div style={{ fontSize: 26, fontWeight: 600 }} className="teal num">
                    {num(m.la, 2)}
                  </div>
                  <div className="dim" style={{ fontSize: 11 }}>
                    {fx.a}
                  </div>
                </div>
              </div>
              <div className="dim" style={{ fontSize: 11.3, marginTop: 10 }}>
                Total {num(m.lh + m.la, 2)} goals expected. Ratings use recency-weighted attack and defence strength
                over the last 18 months with a home-advantage term.
              </div>
            </div>
            <div className={`card card-pad ${isFootball ? "" : "hide-card"}`}>
              <div className="field-label">Season profile</div>
              {teams && teams[hk] ? (
                <div style={{ fontSize: 12.4, display: 'flex', flexDirection: 'column', gap: 6, marginTop: 8 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="truncate">{fx.h}</span>
                    <span className="dim num">
                      {teams[hk].w}W {teams[hk].d}D {teams[hk].l}L · {teams[hk].ppg} ppg
                    </span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="truncate">{fx.a}</span>
                    <span className="dim num">
                      {teams[ak]?.w ?? 0}W {teams[ak]?.d ?? 0}D {teams[ak]?.l ?? 0}L · {teams[ak]?.ppg ?? 0} ppg
                    </span>
                  </div>
                </div>
              ) : (
                <div className="dim" style={{ fontSize: 12, marginTop: 6 }}>
                  No stored results for one of these teams.
                </div>
              )}
            </div>
            <div className="card card-pad">
              <div className="field-label">Model honesty</div>
              <div style={{ fontSize: 11.8, color: 'var(--muted)', marginTop: 6, lineHeight: 1.65 }}>
                Confidence reflects evidence quality (sample size, data completeness) — it is not a probability and
                is never shown above 90%. Blended market-implied probabilities are used only where genuine prices
                exist.
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'Odds & markets' && (
        <div className="card card-pad">
          {!odds && (
            <div className="notice">
              <b>No genuine prices for this fixture.</b> The connected free feeds publish bookmaker prices only for
              finished matches (opening and closing snapshots) and a small upcoming set. Nothing is estimated here —
              connect a free odds provider key under Data &amp; providers to price this fixture.
            </div>
          )}
          {odds && <OddsBlocks mk={odds.mk} />}
        </div>
      )}

      {tab === 'Form & H2H' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="card">
            <div className="card-head">
              <h2>Last 10 · {fx.h}</h2>
            </div>
            <RecentTable rows={recent(hk)} tz={tz} team={hk} teamKey={teamKey} />
          </div>
          <div className="card">
            <div className="card-head">
              <h2>Last 10 · {fx.a}</h2>
            </div>
            <RecentTable rows={recent(ak)} tz={tz} team={ak} teamKey={teamKey} />
          </div>
          <div className="card">
            <div className="card-head">
              <h2>Head to head</h2>
              <div className="right">
                <span className="pill dim">{h2h.length} matches on record</span>
              </div>
            </div>
            {h2h.length === 0 ? (
              <div className="empty">No head-to-head matches stored in the archive.</div>
            ) : (
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Match</th>
                      <th className="right">Score</th>
                      <th className="right">HT</th>
                    </tr>
                  </thead>
                  <tbody>
                    {h2h.map((r) => (
                      <tr key={r.id}>
                        <td className="dim nowrap">{fmtDate(r.ko, tz)}</td>
                        <td>
                          {r.h} <span className="dim">v</span> {r.a}
                        </td>
                        <td className="right num">
                          {r.hg}–{r.ag}
                        </td>
                        <td className="right num dim">
                          {r.hthg === null ? '—' : `${r.hthg}–${r.htag}`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'Streaks' && (
        <div className="card">
          <div className="card-head">
            <h2>Verified streaks attached to these teams</h2>
          </div>
          {(() => {
            const list = (streaks || []).filter((s) => s.tn === fx.hn || s.tn === fx.an);
            if (list.length === 0) return <div className="empty">No qualifying streak for either team (length ≥ 6).</div>;
            return (
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Team</th>
                      <th>Run</th>
                      <th>Venue</th>
                      <th className="right">Length</th>
                      <th className="right">Sample</th>
                      <th>Last verified</th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.slice(0, 30).map((s, i) => (
                      <tr key={i}>
                        <td>{s.t}</td>
                        <td>{s.ml}</td>
                        <td className="dim">{s.v}</td>
                        <td className="right gold num">{s.l}</td>
                        <td className="right dim num">{s.n}</td>
                        <td className="dim">{s.last}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          })()}
        </div>
      )}
    </div>
  );
}

function RecentTable({
  rows,
  tz,
  team,
  teamKey,
}: {
  rows: ResultRow[];
  tz: string;
  team: string;
  teamKey: (n: string) => string;
}) {
  if (rows.length === 0) return <div className="empty">No results stored for this team.</div>;
  return (
    <div className="table-wrap">
      <table className="data">
        <thead>
          <tr>
            <th>Date</th>
            <th>Opponent</th>
            <th className="center">Venue</th>
            <th className="right">Score</th>
            <th className="right">Shots</th>
            <th className="right">Corners</th>
            <th className="right">xG</th>
            <th className="center">Result</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const home = teamKey(r.h) === team;
            const gf = home ? r.hg : r.ag;
            const ga = home ? r.ag : r.hg;
            const shots = home ? [r.hs, r.as] : [r.as, r.hs];
            const corners = home ? [r.hc, r.ac] : [r.ac, r.hc];
            const xg = home ? [r.hx, r.ax] : [r.ax, r.hx];
            const res = gf > ga ? 'W' : gf === ga ? 'D' : 'L';
            return (
              <tr key={r.id}>
                <td className="dim nowrap">{fmtDate(r.ko, tz)}</td>
                <td>{home ? r.a : r.h}</td>
                <td className="center dim">{home ? 'H' : 'A'}</td>
                <td className="right num">
                  {gf}–{ga}
                </td>
                <td className="right num dim">
                  {shots[0] === null ? '—' : `${shots[0]}/${shots[1] ?? '—'}`}
                </td>
                <td className="right num dim">
                  {corners[0] === null ? '—' : `${corners[0]}/${corners[1] ?? '—'}`}
                </td>
                <td className="right num dim">
                  {xg[0] === null ? '—' : `${num(xg[0], 2)}/${num(xg[1] ?? 0, 2)}`}
                </td>
                <td className="center">
                  <span className={`fb ${res}`} style={{ display: 'inline-grid' }}>
                    {res}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function OddsBlocks({ mk }: { mk: OddsBookEntry['mk'] }) {
  const books = [...new Set(mk.flatMap((m) => m.selections.flatMap((s) => Object.keys(s.prices))))];
  return (
    <div>
      {mk.map((market) => (
        <div className="mkt-block" key={market.k + String(market.line)}>
          <div className="mkt-title">
            <h4>{market.label}</h4>
            {market.overround && (
              <span className="pill dim">overround {(market.overround * 100 - 100).toFixed(1)}%</span>
            )}
            <span className="pill dim">{market.selections.length} selections</span>
          </div>
          <div className="table-wrap">
            <table className="data odds-table">
              <thead>
                <tr>
                  <th>Selection</th>
                  {books.map((b) => (
                    <th key={b} className="right">
                      {bookName(b)}
                    </th>
                  ))}
                  <th className="right">Best</th>
                  <th className="right">Avg</th>
                  <th className="right">Implied</th>
                  <th className="right">Open → close</th>
                </tr>
              </thead>
              <tbody>
                {market.selections.map((s) => (
                  <tr key={s.sel}>
                    <td>{selLabel(s.sel)}</td>
                    {books.map((b) => (
                      <td key={b} className="right">
                        <span className={`price ${s.best[0] === b ? 'best' : ''} ${s.prices[b] ? '' : 'none'}`}>
                          {s.prices[b] ? s.prices[b].toFixed(2) : '—'}
                        </span>
                      </td>
                    ))}
                    <td className="right gold num">{s.best[1].toFixed(2)}</td>
                    <td className="right dim num">{s.avg.toFixed(2)}</td>
                    <td className="right dim num">{pct(s.implied, 1)}</td>
                    <td className="right movement">
                      {(s.movement || []).slice(0, 2).map((mv) => (
                        <div key={mv.book}>
                          {bookName(mv.book)} {mv.open.toFixed(2)} → {mv.close.toFixed(2)}{' '}
                          <span className={mv.pct < 0 ? 'down' : 'up'}>
                            ({mv.pct > 0 ? '+' : ''}
                            {mv.pct.toFixed(1)}%)
                          </span>
                        </div>
                      ))}
                      {(!s.movement || s.movement.length === 0) && <span className="dim">—</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
      <div className="dim" style={{ fontSize: 11.3, marginTop: 14 }}>
        Best price = highest quote across the books reporting this selection. Average excludes the market max/average
        aggregate columns. Overround is computed from the book with price coverage on every selection of that market.
      </div>
    </div>
  );
}
