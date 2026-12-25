import { useMemo } from 'react';
import type { Competition, Meta } from '../lib/types';
import { relTime } from '../lib/format';

export default function Coverage({ meta, comps }: { meta: Meta | null; comps?: Competition[] | null }) {
  const byContinent = useMemo(() => {
    const map = new Map<string, Competition[]>();
    (comps || []).forEach((c) => {
      if (!map.has(c.continent)) map.set(c.continent, []);
      map.get(c.continent)!.push(c);
    });
    return [...map.entries()].sort((a, b) => b[1].length - a[1].length);
  }, [comps]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="grid g-4">
        <div className="card kpi">
          <div className="label">Feeds connected</div>
          <div className="value teal">
            {meta ? `${meta.feeds.ok}/${meta.feeds.total}` : '—'}
          </div>
          <div className="foot">last sync {meta ? relTime(meta.generatedAt) : '—'}</div>
        </div>
        <div className="card kpi">
          <div className="label">Competitions</div>
          <div className="value gold">{meta?.counts.competitions ?? '—'}</div>
          <div className="foot">{meta?.coverage.countries} countries</div>
        </div>
        <div className="card kpi">
          <div className="label">Market families priced</div>
          <div className="value">{meta?.coverage.marketFamilies ?? '—'}</div>
          <div className="foot">{meta?.coverage.bookmakers.length} bookmakers</div>
        </div>
        <div className="card kpi">
          <div className="label">Storage size</div>
          <div className="value">
            {meta
              ? `${(Object.values(meta.files || {}).reduce((a, b) => a + b, 0) / 1048576).toFixed(1)} MB`
              : '—'}
          </div>
          <div className="foot">document store, loaded on demand</div>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Providers</h2>
        </div>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Provider</th>
                <th>Role</th>
                <th>Licence</th>
                <th>Status</th>
                <th>Coverage</th>
              </tr>
            </thead>
            <tbody>
              {(meta?.providers || []).map((p) => (
                <tr key={p.name}>
                  <td>{p.name}</td>
                  <td className="dim" style={{ maxWidth: 260 }}>
                    {p.role}
                  </td>
                  <td className="dim">{p.licence}</td>
                  <td>
                    <span className={`pill ${p.status === 'CONNECTED' ? 'teal' : 'gold'}`}>{p.status}</span>
                    {p.env && <div className="mono dim" style={{ marginTop: 4 }}>{p.env}</div>}
                  </td>
                  <td className="dim" style={{ maxWidth: 300 }}>
                    {p.covers}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Market registry</h2>
          <div className="right">
            <span className="pill teal">
              {meta?.markets.filter((m) => m.available).length} priced
            </span>
            <span className="pill dim">
              {meta?.markets.filter((m) => !m.available).length} awaiting a provider
            </span>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Market family</th>
                <th>Status</th>
                <th>Source / requirement</th>
              </tr>
            </thead>
            <tbody>
              {(meta?.markets || []).map((m) => (
                <tr key={m.k}>
                  <td>{m.label}</td>
                  <td>
                    <span className={`pill ${m.available ? 'teal' : 'dim'}`}>
                      {m.available ? 'LIVE' : 'NOT SUPPLIED'}
                    </span>
                  </td>
                  <td className="dim">{m.available ? `${m.source} · ${m.books?.join(', ')}` : m.requires}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Competition coverage</h2>
        </div>
        <div className="card-pad" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {byContinent.map(([continent, list]) => (
            <div key={continent}>
              <div className="field-label">
                {continent} · {list.length} competitions
              </div>
              <div className="chip-row">
                {list
                  .sort((a, b) => b.upcoming - a.upcoming)
                  .map((c) => (
                    <span className="pill" key={c.id} title={`${c.results} results · ${c.upcoming} upcoming`}>
                      {c.country} — {c.name}{' '}
                      <span className="dim" style={{ marginLeft: 4 }}>
                        {c.upcoming}
                      </span>
                    </span>
                  ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="notice teal">
        <b>What “zero cost” really means here.</b> Fixtures, results and the closing prices for match result,
        total-goals and the main Asian handicap are free. Worldwide domestic leagues (Africa, Asia, Oceania), live
        in-play data and the remaining market families are <b>not</b> available for free from any provider with a
        usable API — the terminal registers them and shows them as unavailable rather than pretending. Adding a free
        API-Football key (100 requests/day) or a free The Odds API key (500 credits/month) lights those modules up
        without a code change: the ingestion worker reads <span className="mono">APIFOOTBALL_KEY</span> and{' '}
        <span className="mono">ODDS_API_KEY</span>.
      </div>

      <div className="card card-pad">
        <div className="field-label">Synchronisation</div>
        <div style={{ fontSize: 12.4, color: 'var(--muted)', lineHeight: 1.75, marginTop: 6 }}>
          The ingestion worker (<span className="mono">pipeline/fetch_sources.py</span> →{' '}
          <span className="mono">pipeline/build_data.py</span>) is server-side and browser-independent. It pulls all{' '}
          {meta?.feeds.total ?? 64} feeds, paginates leagues, deduplicates fixtures across providers, rebuilds the
          model, streaks and value tables, and writes the document store atomically. Run it on any schedule
          (<span className="mono">npm run sync</span>); the UI reads whatever the last run produced and shows the
          freshness timestamp in the sidebar.
        </div>
        {meta && meta.feeds.failed.length > 0 && (
          <div className="notice red" style={{ marginTop: 12 }}>
            Failed feeds in the last run: {meta.feeds.failed.join(', ')}
          </div>
        )}
      </div>
    </div>
  );
}
