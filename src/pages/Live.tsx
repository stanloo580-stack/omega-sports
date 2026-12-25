import { useMemo } from 'react';
import type { Fixture } from '../lib/types';
import { countdown, fmtDate, fmtTime, pct } from '../lib/format';
import { ProbBar, StatusPill } from '../components/FixtureRow';
import { usePrefs } from '../App';

export default function Live({ fixtures, go }: { fixtures?: Fixture[] | null; go: (p: string) => void }) {
  const { tz } = usePrefs();

  const inWindow = useMemo(() => {
    if (!fixtures) return [];
    return fixtures
      .filter((f) => f.st === 'IN_PLAY_WINDOW' || (f.st === 'AWAITING' && Date.now() - new Date(f.ko).getTime() < 6 * 3600_000))
      .sort((a, b) => a.ko.localeCompare(b.ko));
  }, [fixtures]);

  const justFinished = useMemo(() => {
    if (!fixtures) return [];
    return fixtures
      .filter((f) => f.st === 'FINISHED' && f.hg !== null)
      .sort((a, b) => b.ko.localeCompare(a.ko))
      .slice(0, 12);
  }, [fixtures]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="notice">
        <b>Live feed status: not connected.</b> The two free providers this terminal uses publish fixture calendars
        and closing results — neither carries an in-play feed. Matches inside their play window are listed below so
        you can see what is happening right now, but <b>no score, minute or event is ever simulated</b>. Connect a
        free API-Football key under <a style={{ color: 'var(--gold)' }} onClick={() => go('coverage')}>Data &amp; providers</a> to
        switch this page to real in-play scores, minutes and events.
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Matches in their play window</h2>
          <div className="right">
            <span className="pill gold">{inWindow.length} now</span>
          </div>
        </div>
        <div className="fixture-list">
          {inWindow.length === 0 && (
            <div className="empty">
              <b>No match window is currently open</b>
              Nothing in the covered competitions kicked off in the last few hours.
            </div>
          )}
          {inWindow.map((f) => (
            <div
              key={f.id}
              className="fx-row"
              style={{ gridTemplateColumns: '76px minmax(0,1fr) 160px 110px' }}
              onClick={() => go(`match/${encodeURIComponent(f.id)}`)}
            >
              <div className="fx-time">
                <b>{fmtTime(f.ko, tz)}</b>
                <span>{fmtDate(f.ko, tz)}</span>
              </div>
              <div className="fx-teams">
                <div className="team">
                  {f.h} <span className="dim">v</span> {f.a}
                </div>
                <div className="meta">
                  <span>{f.cn}</span>
                  <span className="dim">kicked off {countdown(f.ko).replace('kicked off', 'just now')}</span>
                </div>
              </div>
              <div className="fx-prob">
                <ProbBar h={(f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).h} d={(f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).d} a={(f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).a} />
              </div>
              <div className="fx-score">
                <span className="dim" style={{ fontSize: 11 }}>
                  score pending
                </span>
                <div style={{ marginTop: 4 }}>
                  <StatusPill st={f.st} />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Latest confirmed results</h2>
          <div className="right">
            <span className="pill dim">{justFinished.length}</span>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Date</th>
                <th>Match</th>
                <th>Competition</th>
                <th className="right">Score</th>
                <th className="right">Model had</th>
              </tr>
            </thead>
            <tbody>
              {justFinished.map((f) => (
                <tr key={f.id} style={{ cursor: 'pointer' }} onClick={() => go(`match/${encodeURIComponent(f.id)}`)}>
                  <td className="dim nowrap">{fmtDate(f.ko, tz)}</td>
                  <td>
                    {f.h} <span className="dim">v</span> {f.a}
                  </td>
                  <td className="dim">{f.cn}</td>
                  <td className="right num gold">
                    {f.hg}–{f.ag}
                  </td>
                  <td className="right dim num">{pct(Math.max((f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).h, (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).d, (f.mdl?.p || { h: 0.33, d: 0.33, a: 0.34, over: {} }).a), 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
