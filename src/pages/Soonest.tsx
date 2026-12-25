import { useMemo, useState } from 'react';
import type { Fixture } from '../lib/types';
import { useJson } from '../lib/data';
import { countdown, fmtTime, pct } from '../lib/format';
import { ConfPill } from '../components/FixtureRow';
import { usePrefs } from '../App';

export default function Soonest({ go }: { go: (p: string) => void }) {
  const { tz } = usePrefs();
  const { data: soonest, loading } = useJson<(Fixture & { countdown: number; top_prob: number })[]>('soonest.json');
  const [onlyStreaks, setOnlyStreaks] = useState(true);
  const [minProb, setMinProb] = useState('55');

  const list = useMemo(() => {
    if (!soonest) return [];
    const min = Number(minProb) / 100;
    return soonest.filter((f) => {
      if (onlyStreaks && f.tags.length === 0) return false;
      if (f.top_prob < min) return false;
      return true;
    });
  }, [soonest, onlyStreaks, minProb]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="card-head" style={{ padding: '0 0 12px', border: 'none' }}>
          <h2>🔥 Soonest — upcoming matches with verified statistical backing</h2>
        </div>
        <div className="chip-row" style={{ alignItems: 'center' }}>
          <button className={`chip ${onlyStreaks ? 'on' : ''}`} onClick={() => setOnlyStreaks((v) => !v)}>
            Only matches with an active verified streak
          </button>
          <span className="dim" style={{ fontSize: 12, marginLeft: 8 }}>
            Min top probability
          </span>
          <select className="field" style={{ width: 90 }} value={minProb} onChange={(e) => setMinProb(e.target.value)}>
            {['45', '50', '55', '60', '65', '70'].map((v) => (
              <option key={v} value={v}>
                {v}%
              </option>
            ))}
          </select>
          <span className="dim" style={{ fontSize: 12, marginLeft: 'auto' }}>
            {list.length} matches
          </span>
        </div>
      </div>

      {loading && <div className="card empty">Scanning the next 96 hours…</div>}

      <div className="grid g-2">
        {list.map((f) => {
          const best = [
            { k: 'Home', v: (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).h },
            { k: 'Draw', v: (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).d },
            { k: 'Away', v: (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).a },
          ].sort((a, b) => b.v - a.v)[0];
          return (
            <div className="card card-pad" key={f.id} style={{ cursor: 'pointer' }} onClick={() => go(`match/${encodeURIComponent(f.id)}`)}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                <span className="pill gold">{countdown(f.ko)}</span>
                <span className="pill dim">{fmtTime(f.ko, tz)}</span>
                <span className="pill dim">{f.cn}</span>
                <div style={{ marginLeft: 'auto' }}>
                  <ConfPill conf={f.mdl.conf} />
                </div>
              </div>
              <div style={{ fontSize: 15, fontWeight: 600 }}>
                {f.h} <span className="dim" style={{ fontSize: 12 }}>v</span> {f.a}
              </div>
              <div style={{ display: 'flex', gap: 14, marginTop: 10, fontSize: 12.3 }}>
                <span>
                  Top: <b className="gold">{best.k}</b> {pct(best.v)}
                </span>
                <span className="dim">
                  xG {f.mdl.lh.toFixed(2)}–{f.mdl.la.toFixed(2)}
                </span>
                <span className="dim">BTTS {pct((f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).btts, 0)}</span>
                <span className="dim">O2.5 {pct((f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} })?.over?.['2.5'], 0)}</span>
              </div>
              {f.tags.length > 0 && (
                <div className="chip-row" style={{ marginTop: 10 }}>
                  {f.tags.slice(0, 3).map((t, i) => (
                    <span className="pill teal" key={i}>
                      {t.t}: {t.l}× {t.ml.replace('Consecutive ', '')} ({t.v.toLowerCase()})
                    </span>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {!loading && list.length === 0 && (
        <div className="card empty">
          <b>Nothing qualifies</b>
          No match in the next four days combines an active verified streak with the probability floor you set.
        </div>
      )}
    </div>
  );
}
