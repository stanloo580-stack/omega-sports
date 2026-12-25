import { useJson } from '../lib/data';
import { fmtDateTime, pct, num } from '../lib/format';
import { usePrefs } from '../App';

type Provider = {
  provider: string;
  sport: string | null;
  state: string;
  key_required: number;
  key_present: number;
  last_attempt: string | null;
  last_success: string | null;
  last_error: string | null;
  notes: string | null;
};

type Run = {
  id: number;
  started_at: string;
  finished_at: string | null;
  provider: string | null;
  sport: string | null;
  status: string | null;
  rows_in: number;
  rows_written: number;
  rows_rejected: number;
  errors: string | null;
  duration_ms: number | null;
};

type SportRow = {
  sport: string;
  matches: number;
  finished: number;
  scheduled: number;
  predictions: number;
  oddsSnapshots: number;
};

type ErrorRow = {
  at: string;
  provider: string;
  endpoint: string | null;
  http_status: number | null;
  message: string;
};

type Msi = {
  generatedAt: string;
  counts: Record<string, number>;
  sports: SportRow[];
  providers: Provider[];
  syncRuns: Run[];
  errors: ErrorRow[];
  calibration: { settled: number; brier: number | null; log_loss: number | null; hit_rate: number | null };
};

type AuditFixture = {
  id: string;
  sport: string;
  competition: string;
  home: string;
  away: string;
  kickoff_utc: string;
  status: string;
  provider: string;
  provenance: string;
};

type AuditHistory = {
  kickoff_utc: string;
  home_name: string;
  away_name: string;
  home_score: number;
  away_score: number;
};

type AuditOdds = {
  provider: string;
  market: string;
  line: number | null;
  home_price: number | null;
  draw_price: number | null;
  away_price: number | null;
};

type AuditPrediction = {
  id: number | null;
  modelVersion: string | null;
  generatedAt: string | null;
  pHome: number | null;
  pDraw: number | null;
  pAway: number | null;
  expHome: number | null;
  expAway: number | null;
  confidence: string | null;
  sampleSize: number | null;
  status: string | null;
};

type AuditAvailable = {
  available: true;
  generatedAt?: string;
  fixture: AuditFixture;
  history?: AuditHistory[];
  odds?: AuditOdds[];
  modelInputs?: Record<string, unknown>;
  prediction: AuditPrediction;
  persisted?: { predictionsTable: number; oddsRows: number; historyRows: number };
};

type AuditUnavailable = { available: false; reason?: string };

type Audit = AuditAvailable | AuditUnavailable;

export default function Engine() {
  const { tz } = usePrefs();
  const { data: msi, loading } = useJson<Msi>('msi.json');
  const { data: audit } = useJson<Audit>('audit.json');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
          <h2>Engine, providers &amp; audit trail</h2>
        </div>
        <p className="dim" style={{ fontSize: 13, margin: 0 }}>
          Every fixture, score, rating and price on this site comes from a named provider and is stored in the
          database. Where a provider needs a key that has not been supplied, the status below says so and the
          affected views show DATA UNAVAILABLE rather than inventing a number.
        </p>
      </div>

      {loading && <div className="card empty">Loading engine status…</div>}

      {msi && (
        <>
          <div className="grid g-4">
            <div className="card card-pad kpi">
              <div className="dim">Matches stored</div>
              <div className="num" style={{ fontSize: 24 }}>{msi.counts.matches?.toLocaleString()}</div>
            </div>
            <div className="card card-pad kpi">
              <div className="dim">Predictions stored</div>
              <div className="num" style={{ fontSize: 24 }}>{msi.counts.predictions?.toLocaleString()}</div>
            </div>
            <div className="card card-pad kpi">
              <div className="dim">Graded outcomes</div>
              <div className="num" style={{ fontSize: 24 }}>{msi.counts.settled?.toLocaleString()}</div>
            </div>
            <div className="card card-pad kpi">
              <div className="dim">Odds snapshots</div>
              <div className="num" style={{ fontSize: 24 }}>{msi.counts.oddsSnapshots?.toLocaleString()}</div>
            </div>
          </div>

          <div className="card card-pad">
            <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
              <h3>Providers</h3>
            </div>
            <div className="table-wrap">
              <table className="odds-table">
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th>Sport</th>
                    <th>State</th>
                    <th>Last success</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {msi.providers.map((p) => (
                    <tr key={p.provider}>
                      <td className="mono" style={{ fontSize: 12 }}>{p.provider}</td>
                      <td className="dim">{p.sport || '—'}</td>
                      <td>
                        <span className={p.state === 'CONNECTED' ? 'teal' : 'red'}>{p.state}</span>
                      </td>
                      <td className="dim nowrap">
                        {p.last_success ? fmtDateTime(p.last_success, tz) : '—'}
                      </td>
                      <td className="dim" style={{ fontSize: 12 }}>
                        {p.state === 'KEY_MISSING' ? p.notes : p.last_error || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card card-pad">
            <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
              <h3>Recent synchronisation runs</h3>
            </div>
            <div className="table-wrap">
              <table className="odds-table">
                <thead>
                  <tr>
                    <th>Started</th>
                    <th>Provider</th>
                    <th>Status</th>
                    <th>In</th>
                    <th>Written</th>
                    <th>Rejected</th>
                    <th>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {msi.syncRuns.slice(0, 25).map((r) => (
                    <tr key={r.id}>
                      <td className="nowrap dim">{fmtDateTime(r.started_at, tz)}</td>
                      <td className="mono" style={{ fontSize: 12 }}>{r.provider}</td>
                      <td>{r.status}</td>
                      <td className="num">{r.rows_in}</td>
                      <td className="num">{r.rows_written}</td>
                      <td className="num">{r.rows_rejected}</td>
                      <td className="num">{r.duration_ms ? `${(r.duration_ms / 1000).toFixed(1)}s` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {msi.errors.length > 0 && (
            <div className="card card-pad">
              <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
                <h3>Recorded provider errors</h3>
              </div>
              <div className="table-wrap">
                <table className="odds-table">
                  <thead>
                    <tr>
                      <th>When</th>
                      <th>Provider</th>
                      <th>Status</th>
                      <th>Message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {msi.errors.slice(0, 15).map((e, i) => (
                      <tr key={i}>
                        <td className="nowrap dim">{fmtDateTime(e.at, tz)}</td>
                        <td className="mono" style={{ fontSize: 12 }}>{e.provider}</td>
                        <td className="num">{e.http_status ?? '—'}</td>
                        <td className="dim" style={{ fontSize: 12 }}>{String(e.message).slice(0, 160)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
          <h3>Production audit — one real fixture through the whole chain</h3>
        </div>
        {!audit && <div className="empty">Loading audit…</div>}
        {audit && !audit.available && <div className="empty">{audit.reason || 'Audit evidence unavailable.'}</div>}
        {audit && audit.available && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div>
              <div className="dim" style={{ fontSize: 12 }}>1 · Fixture fetched from provider</div>
              <div>
                <strong>{audit.fixture.home}</strong> vs <strong>{audit.fixture.away}</strong> —{' '}
                {fmtDateTime(audit.fixture.kickoff_utc, tz)} · {audit.fixture.competition} ·{' '}
                <span className="dim">{audit.fixture.provider}</span>
              </div>
            </div>

            <div>
              <div className="dim" style={{ fontSize: 12 }}>
                2 · Historical results used as model input ({audit.history?.length || 0} rows)
              </div>
              <div className="table-wrap">
                <table className="odds-table">
                  <tbody>
                    {(audit.history || []).slice(0, 6).map((h, i) => (
                      <tr key={i}>
                        <td className="nowrap dim">{fmtDateTime(h.kickoff_utc, tz)}</td>
                        <td>{h.home_name}</td>
                        <td className="num">{h.home_score}–{h.away_score}</td>
                        <td>{h.away_name}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <div className="dim" style={{ fontSize: 12 }}>
                3 · Bookmaker prices stored for this fixture ({audit.odds?.length || 0} rows)
              </div>
              {(audit.odds || []).length === 0 ? (
                <div className="dim">No price published for this fixture — DATA UNAVAILABLE (no number is invented).</div>
              ) : (
                <div className="table-wrap">
                  <table className="odds-table">
                    <thead>
                      <tr>
                        <th>Book</th>
                        <th>Market</th>
                        <th>Line</th>
                        <th>Home</th>
                        <th>Draw</th>
                        <th>Away</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(audit.odds || []).slice(0, 6).map((o, i) => (
                        <tr key={i}>
                          <td>{o.provider}</td>
                          <td>{o.market}</td>
                          <td className="num">{o.line ?? '—'}</td>
                          <td className="num">{o.home_price ?? '—'}</td>
                          <td className="num">{o.draw_price ?? '—'}</td>
                          <td className="num">{o.away_price ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div>
              <div className="dim" style={{ fontSize: 12 }}>4 · Model inputs</div>
              <pre className="mono" style={{ fontSize: 11, whiteSpace: 'pre-wrap', margin: 0 }}>
                {JSON.stringify(audit.modelInputs, null, 1)}
              </pre>
            </div>

            <div>
              <div className="dim" style={{ fontSize: 12 }}>5 · Prediction written to the database</div>
              <div>
                {pct(audit.prediction.pHome)} / {pct(audit.prediction.pDraw)} / {pct(audit.prediction.pAway)} · expected
                goals {num(audit.prediction.expHome, 2)} – {num(audit.prediction.expAway, 2)} ·{' '}
                {audit.prediction.confidence} confidence · sample {audit.prediction.sampleSize} ·{' '}
                <span className="dim">{audit.prediction.modelVersion}</span>
              </div>
              <div className="dim" style={{ fontSize: 12 }}>
                rows in predictions table for this match: {audit.persisted?.predictionsTable}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
