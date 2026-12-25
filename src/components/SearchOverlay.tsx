import { useMemo, useState } from 'react';
import type { Competition, Fixture } from '../lib/types';
import { fmtDateTime } from '../lib/format';

type Props = {
  fixtures: Fixture[];
  comps: Competition[];
  onClose: () => void;
  go: (p: string) => void;
};

export default function SearchOverlay({ fixtures, comps, onClose, go }: Props) {
  const [q, setQ] = useState('');

  const results = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (term.length < 2) return [];
    const out: { label: string; sub: string; type: string; action: () => void }[] = [];

    comps
      .filter((c) => `${c.name} ${c.country}`.toLowerCase().includes(term))
      .slice(0, 5)
      .forEach((c) =>
        out.push({
          label: c.name,
          sub: `${c.country} · ${c.upcoming} upcoming · ${c.results} results`,
          type: 'competition',
          action: () => {
            go(`fixtures?comp=${c.id}`);
            onClose();
          },
        }),
      );

    const seenTeams = new Set<string>();
    fixtures.forEach((f) => {
      for (const t of [f.h, f.a]) {
        const key = t.toLowerCase();
        if (!seenTeams.has(key) && key.includes(term)) {
          seenTeams.add(key);
          out.push({
            label: t,
            sub: `${f.cn} · ${f.co}`,
            type: 'team',
            action: () => {
              go(`fixtures?q=${encodeURIComponent(t)}`);
              onClose();
            },
          });
        }
      }
    });

    fixtures
      .filter((f) => `${f.h} ${f.a} ${f.cn}`.toLowerCase().includes(term))
      .slice(0, 8)
      .forEach((f) =>
        out.push({
          label: `${f.h} v ${f.a}`,
          sub: `${f.cn} · ${fmtDateTime(f.ko, ' Africa/Lagos'.trim())}`,
          type: 'fixture',
          action: () => {
            go(`match/${encodeURIComponent(f.id)}`);
            onClose();
          },
        }),
      );

    return out.slice(0, 14);
  }, [q, fixtures, comps, go, onClose]);

  return (
    <div className="overlay" onClick={onClose}>
      <div className="search-panel" onClick={(e) => e.stopPropagation()}>
        <input
          className="search-input"
          autoFocus
          placeholder="Search a team, a competition or a fixture…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && results[0]) results[0].action();
          }}
        />
        <div className="search-results">
          {q.trim().length < 2 && (
            <div className="empty" style={{ padding: '26px 16px' }}>
              Type at least two characters. Global search covers {fixtures.length.toLocaleString()} fixtures,{' '}
              {comps.length} competitions and every team in the database.
            </div>
          )}
          {q.trim().length >= 2 && results.length === 0 && (
            <div className="empty">
              <b>No match</b>
              Nothing in the connected feeds matches “{q}”. Coverage may not extend to that competition —
              check Data &amp; providers.
            </div>
          )}
          {results.map((r, i) => (
            <div className="search-row" key={i} onClick={r.action}>
              <div>
                <div style={{ fontSize: 13 }}>{r.label}</div>
                <div style={{ fontSize: 11, color: 'var(--muted-2)' }}>{r.sub}</div>
              </div>
              <span className="type">{r.type}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
