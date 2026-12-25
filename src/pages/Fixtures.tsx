import { useEffect, useMemo, useState, useRef } from 'react';
import type { Competition, Fixture } from '../lib/types';
import { addDaysKey, dateKey, fmtDate, nowKey } from '../lib/format';
import { FixtureRow } from '../components/FixtureRow';
import { usePrefs } from '../App';

type Props = {
  fixtures?: Fixture[] | null;
  comps?: Competition[] | null;
  go: (p: string) => void;
  query?: string;
};

const RANGES = [
  { id: 'today', label: 'Today' },
  { id: 'tomorrow', label: 'Tomorrow' },
  { id: 'yesterday', label: 'Yesterday' },
  { id: '7', label: 'Next 7 days' },
  { id: '14', label: 'Next 14 days' },
  { id: '30', label: 'Next 30 days' },
  { id: 'all', label: 'All upcoming' },
  { id: 'custom', label: 'Custom' },
];

export default function Fixtures({ fixtures, comps, go, query = '' }: Props) {
  const { tz, favourites } = usePrefs();
  const params = new URLSearchParams(query);
  const [range, setRange] = useState(params.get('range') || 'today');
  const [from, setFrom] = useState(nowKey(tz));
  const [to, setTo] = useState(addDaysKey(nowKey(tz), 7));
  const [continent, setContinent] = useState('all');
  const [country, setCountry] = useState('all');
  const [comp, setComp] = useState(params.get('comp') || 'all');
  const [q, setQ] = useState(params.get('q') || '');
  const [onlyFav, setOnlyFav] = useState(false);
  const [onlyPriced, setOnlyPriced] = useState(false);
  const [limit, setLimit] = useState(60);

  // --- Omega Fixtures filter + scroll persistence ---
  const __fxRestored = useRef(false);

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem('omega_fixtures_state');
      if (raw) {
        const saved = JSON.parse(raw);
        if (saved.range !== undefined) setRange(saved.range);
        if (saved.from !== undefined) setFrom(saved.from);
        if (saved.to !== undefined) setTo(saved.to);
        if (saved.continent !== undefined) setContinent(saved.continent);
        if (saved.country !== undefined) setCountry(saved.country);
        if (saved.comp !== undefined) setComp(saved.comp);
        if (saved.q !== undefined) setQ(saved.q);
        if (saved.onlyFav !== undefined) setOnlyFav(saved.onlyFav);
        if (saved.onlyPriced !== undefined) setOnlyPriced(saved.onlyPriced);
        if (saved.limit !== undefined) setLimit(saved.limit);
        if (saved.scrollY != null) {
          setTimeout(() => window.scrollTo(0, saved.scrollY), 120);
        }
      }
    } catch {}
    __fxRestored.current = true;
  }, []);

  useEffect(() => {
    if (!__fxRestored.current) return;
    try {
      const prevRaw = sessionStorage.getItem('omega_fixtures_state');
      const prev = prevRaw ? JSON.parse(prevRaw) : {};
      sessionStorage.setItem('omega_fixtures_state', JSON.stringify({
        ...prev,
        range: range, from: from, to: to, continent: continent, country: country, comp: comp, q: q, onlyFav: onlyFav, onlyPriced: onlyPriced, limit: limit,
        scrollY: window.scrollY
      }));
    } catch {}
  }, [range, from, to, continent, country, comp, q, onlyFav, onlyPriced, limit]);

  useEffect(() => {
    
  // --- Omega scroll to exact clicked match ---
  useEffect(() => {
    try {
      const targetId = sessionStorage.getItem('omega_last_fixture_id');
      if (!targetId) return;
      if (sessionStorage.getItem('omega_scrolled_to_fx') === '1') return;
      const idx = filtered.findIndex((f: any) => String(f.id) === targetId);
      if (idx >= limit && idx < 2000) {
        setLimit(idx + 25);
      }
    } catch {}
  }, [filtered, limit]);

  useEffect(() => {
    try {
      const targetId = sessionStorage.getItem('omega_last_fixture_id');
      if (!targetId) return;
      if (sessionStorage.getItem('omega_scrolled_to_fx') === '1') return;
      const timer = setTimeout(() => {
        const rows = Array.from(document.querySelectorAll('.fx-row'));
        const el = rows.find((r) => r.getAttribute('data-fx-id') === targetId) as HTMLElement | undefined;
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
          el.classList.add('fx-flash');
          sessionStorage.setItem('omega_scrolled_to_fx', '1');
          setTimeout(() => el.classList.remove('fx-flash'), 2600);
        }
      }, 350);
      return () => clearTimeout(timer);
    } catch {}
  }, [filtered, limit]);

return () => {
      try {
        const prevRaw = sessionStorage.getItem('omega_fixtures_state');
        const prev = prevRaw ? JSON.parse(prevRaw) : {};
        prev.scrollY = window.scrollY;
        sessionStorage.setItem('omega_fixtures_state', JSON.stringify(prev));
      } catch {}
    };
  }, []);


  useEffect(() => {
    if (params.get('comp')) setComp(params.get('comp')!);
    if (params.get('q')) setQ(params.get('q')!);
  }, [query]);

  const today = nowKey(tz);

  const rangeBounds = useMemo(() => {
    if (range === 'today') return [today, today];
    if (range === 'tomorrow') return [addDaysKey(today, 1), addDaysKey(today, 1)];
    if (range === 'yesterday') return [addDaysKey(today, -1), addDaysKey(today, -1)];
    if (range === 'all') return [today, '9999-12-31'];
    if (range === 'custom') return [from, to];
    return [today, addDaysKey(today, Number(range))];
  }, [range, today, from, to]);

  const filtered = useMemo(() => {
    if (!fixtures) return [];
    const [lo, hi] = rangeBounds;
    const term = q.trim().toLowerCase();
    return fixtures.filter((f) => {
      const k = dateKey(f.ko, tz);
      if (k < lo || k > hi) return false;
      if (continent !== 'all' && f.ct !== continent) return false;
      if (country !== 'all' && f.co !== country) return false;
      if (comp !== 'all' && f.c !== comp) return false;
      if (onlyPriced && !f.has_odds) return false;
      if (onlyFav && !(favourites.includes(f.hn) || favourites.includes(f.an))) return false;
      if (term && !`${f.h} ${f.a} ${f.cn} ${f.co}`.toLowerCase().includes(term)) return false;
      return true;
    });
  }, [fixtures, rangeBounds, tz, continent, country, comp, q, onlyPriced, onlyFav, favourites]);

  const grouped = useMemo(() => {
    const map = new Map<string, Fixture[]>();
    filtered.forEach((f) => {
      const k = dateKey(f.ko, tz);
      if (!map.has(k)) map.set(k, []);
      map.get(k)!.push(f);
    });
    return [...map.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  }, [filtered, tz]);

  const countries = useMemo(() => {
    if (!comps) return [];
    return [...new Set(comps.filter((c) => continent === 'all' || c.continent === continent).map((c) => c.country))].sort();
  }, [comps, continent]);

  const compOptions = useMemo(() => {
    if (!comps) return [];
    return comps
      .filter((c) => (continent === 'all' || c.continent === continent) && (country === 'all' || c.country === country))
      .sort((a, b) => a.country.localeCompare(b.country) || a.name.localeCompare(b.name));
  }, [comps, continent, country]);

  const visible = grouped.flatMap(([, list]) => list).slice(0, limit);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="card card-pad">
        <div className="chip-row">
          {RANGES.map((r) => (
            <button key={r.id} className={`chip ${range === r.id ? 'on' : ''}`} onClick={() => setRange(r.id)}>
              {r.label}
            </button>
          ))}
        </div>

        {range === 'custom' && (
          <div className="grid g-4" style={{ marginTop: 12 }}>
            <div>
              <label className="field-label">From</label>
              <input className="field" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
            </div>
            <div>
              <label className="field-label">To</label>
              <input className="field" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
            </div>
          </div>
        )}

        <div className="grid g-4" style={{ marginTop: 12 }}>
          <div>
            <label className="field-label">Continent</label>
            <select
              className="field"
              value={continent}
              onChange={(e) => {
                setContinent(e.target.value);
                setCountry('all');
                setComp('all');
              }}
            >
              <option value="all">All continents</option>
              {[...new Set((comps || []).map((c) => c.continent))].sort().map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Country</label>
            <select
              className="field"
              value={country}
              onChange={(e) => {
                setCountry(e.target.value);
                setComp('all');
              }}
            >
              <option value="all">All countries</option>
              {countries.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Competition</label>
            <select className="field" value={comp} onChange={(e) => setComp(e.target.value)}>
              <option value="all">All competitions</option>
              {compOptions.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.country} — {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Search</label>
            <input
              className="field"
              placeholder="Team or competition"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
        </div>

        <div className="chip-row" style={{ marginTop: 12, alignItems: 'center' }}>
          <button className={`chip ${onlyPriced ? 'on' : ''}`} onClick={() => setOnlyPriced((v) => !v)}>
            With genuine prices
          </button>
          <button className={`chip ${onlyFav ? 'on' : ''}`} onClick={() => setOnlyFav((v) => !v)}>
            ★ Favourites only
          </button>
          <span className="dim" style={{ fontSize: 12, marginLeft: 'auto' }}>
            {filtered.length.toLocaleString()} fixtures · {grouped.length} match days
          </span>
        </div>
      </div>

      {grouped.length === 0 && (
        <div className="card empty">
          <b>No fixtures in this window</b>
          Try a wider date range, or clear the filters. Coverage is limited to the competitions listed under Data
          &amp; providers.
        </div>
      )}

      {grouped.map(([day, list]) => {
        const shown = list.filter((f) => visible.includes(f));
        if (shown.length === 0) return null;
        return (
          <div className="card" key={day}>
            <div className="card-head">
              <h2>{fmtDate(`${day}T12:00:00Z`, tz)}</h2>
              <div className="right">
                <span className="pill dim">{list.length} fixtures</span>
              </div>
            </div>
            <div className="fixture-list">
              {shown.map((f) => (
                <FixtureRow key={f.id} fx={f} go={go} />
              ))}
            </div>
          </div>
        );
      })}

      {filtered.length > limit && (
        <button className="btn gold" style={{ alignSelf: 'center', padding: '10px 22px' }} onClick={() => setLimit((l) => l + 80)}>
          Load more ({filtered.length - limit} remaining)
        </button>
      )}
    </div>
  );
}
