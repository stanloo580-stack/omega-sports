import type { Fixture } from '../lib/types';
import { fmtTime, fmtDate, pct } from '../lib/format';
import { usePrefs } from '../App';

export function ProbBar({ h, d, a }: { h: number; d: number; a: number }) {
  return (
    <div>
      <div className="probbar">
        <i className="bar-gold" style={{ width: `${h * 100}%` }} />
        <i style={{ width: `${d * 100}%`, background: '#41506a' }} />
        <i className="bar-teal" style={{ width: `${a * 100}%` }} />
      </div>
      <div className="prob-legend">
        <span>{pct(h, 0)}</span>
        <span>{pct(d, 0)}</span>
        <span>{pct(a, 0)}</span>
      </div>
    </div>
  );
}

export function ConfPill({ conf }: { conf: string }) {
  const cls = conf === 'HIGH' ? 'teal' : conf === 'MEDIUM' ? 'gold' : 'dim';
  return <span className={`pill ${cls}`}>{conf}</span>;
}

export function StatusPill({ st }: { st: Fixture['st'] }) {
  if (st === 'FINISHED') return <span className="pill dim">FT</span>;
  if (st === 'IN_PLAY_WINDOW') return <span className="pill red">in window</span>;
  if (st === 'AWAITING') return <span className="pill gold">awaiting result</span>;
  return null;
}

export function FixtureRow({ fx, go }: { fx: Fixture; go: (p: string) => void }) {
  const { tz, saved, toggleSaved, favourites, toggleFavourite } = usePrefs();
  const isFav = favourites.includes(fx.hn) || favourites.includes(fx.an);
  return (
    <div
      className="fx-row"
      data-fx-id={fx.id}
      onClick={() => {
        try {
          sessionStorage.setItem('omega_last_fixture_id', String(fx.id));
          sessionStorage.removeItem('omega_scrolled_to_fx');
        } catch {}
        go(`match/${encodeURIComponent(fx.id)}`);
      }}
    >
      <div className="fx-time">
        <b>{fmtTime(fx.ko, tz)}</b>
        <span>{fmtDate(fx.ko, tz)}</span>
      </div>
      <div className="fx-teams">
        <div className="team">
          <span className="truncate">{fx.h}</span>
          {isFav && <span style={{ color: 'var(--gold)', fontSize: 10 }}>★</span>}
          <span className="dim" style={{ fontSize: 11 }}>
            v
          </span>
          <span className="truncate">{fx.a}</span>
        </div>
        <div className="meta">
          <span>
            {fx.cn} · {fx.co}
          </span>
          {fx.tags.slice(0, 2).map((t, i) => (
            <span key={i} className="pill gold" style={{ fontSize: 9.5 }}>
              {t.l}× {t.ml.replace('Consecutive ', '')}
            </span>
          ))}
          {fx.has_odds && <span className="pill teal" style={{ fontSize: 9.5 }}>prices</span>}
        </div>
      </div>
      <div className="fx-prob">
        <ProbBar h={(fx.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).h} d={(fx.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).d} a={(fx.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).a} />
      </div>
      <div className="fx-score">
        {fx.hg !== null && fx.ag !== null ? (
          <b>
            {fx.hg}–{fx.ag}
          </b>
        ) : (
          <span className="dim" style={{ fontSize: 11 }}>
            {(fx.mdl?.lh ?? 0).toFixed(1)}–{(fx.mdl?.la ?? 0).toFixed(1)} xG
          </span>
        )}
        <div style={{ marginTop: 4 }}>
          <StatusPill st={fx.st} />
        </div>
        <button
          className="btn ghost"
          style={{ marginTop: 6, padding: '2px 7px', fontSize: 11 }}
          onClick={(e) => {
            e.stopPropagation();
            toggleSaved(fx.id);
          }}
          title="Add to watchlist"
        >
          {saved.includes(fx.id) ? '★ saved' : '☆ save'}
        </button>
      </div>
    </div>
  );
}
