import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { Meta, Fixture, Competition } from './lib/types';
import { useJson } from './lib/data';
import { TZ_OPTIONS, fmtDate, relTime, tzLabel } from './lib/format';
import Dashboard from './pages/Dashboard';
import Fixtures from './pages/Fixtures';
import ValueFinder from './pages/ValueFinder';
import PerformanceLab from './pages/PerformanceLab';
import RiskIntel from './pages/RiskIntel';
import ResearchAssistant from './pages/ResearchAssistant';
import GlobalCoverage from './pages/GlobalCoverage';
import Match from './pages/Match';
import OddsCentre from './pages/OddsCentre';
import Live from './pages/Live';
import Soonest from './pages/Soonest';
import Streaks from './pages/Streaks';
import BestOdds from './pages/BestOdds';
import Coverage from './pages/Coverage';
import Predictions from './pages/Predictions';
import MultiSport from './pages/MultiSport';
import Engine from './pages/Engine';
import SearchOverlay from './components/SearchOverlay';

type Prefs = {
  tz: string;
  setTz: (v: string) => void;
  favourites: string[];
  toggleFavourite: (team: string) => void;
  saved: string[];
  toggleSaved: (id: string) => void;
};

const PrefsCtx = createContext<Prefs>({
  tz: 'Africa/Lagos',
  setTz: () => {},
  favourites: [],
  toggleFavourite: () => {},
  saved: [],
  toggleSaved: () => {},
});

export const usePrefs = () => useContext(PrefsCtx);

const read = (k: string, fallback: string[]): string[] => {
  try {
    const raw = localStorage.getItem(k);
    return raw ? (JSON.parse(raw) as string[]) : fallback;
  } catch {
    return fallback;
  }
};

const NAV = [
  { id: 'dashboard', label: 'Overview', ico: '◎' },
  { id: 'fixtures', label: 'Fixtures', ico: '▤' },
  { id: 'live', label: 'Live centre', ico: '◉' },
  { id: 'odds', label: 'Odds centre', ico: '⚖' },
  { id: 'soonest', label: 'Soonest', ico: '🔥' },
  { id: 'streaks', label: 'Longest streaks', ico: '🏆' },
  { id: 'value', label: 'Best odds', ico: '💎' },
  { id: 'value_finder', label: 'Value Finder', icon: '💎' },
    { id: 'performance', label: 'Performance Lab', icon: '📊' },
    { id: 'risk', label: 'Risk Intel', icon: '🛡️' },
    { id: 'research', label: 'Research AI', icon: '🧠' },
    { id: 'global', label: 'Global Coverage', icon: '🌍' },
    { id: 'predictions', label: 'Prediction record', ico: '🧠' },
  { id: 'multisport', label: 'Multi-sport', ico: '🏀' },
  { id: 'engine', label: 'Engine & audit', ico: '⛁' },
  { id: 'coverage', label: 'Coverage', ico: '▦' },
];

function useHashRoute(): [{ parts: string[]; query: string }, (p: string) => void] {
  const parse = () => {
    const raw = window.location.hash.replace(/^#\/?/, '') || 'dashboard';
    const [path, query = ''] = raw.split('?');
    return { parts: path.split('/').filter(Boolean), query };
  };
  const [route, setRoute] = useState(parse);
  useEffect(() => {
    const onChange = () => setRoute(parse());
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  const go = useCallback((p: string) => {
    window.location.hash = `#/${p}`;
    window.scrollTo({ top: 0 });
  }, []);
  return [route, go];
}

export default function App() {
  const [{ parts, query }, go] = useHashRoute();
  const page = parts[0] || 'dashboard';
  const param = parts[1];

  const { data: meta } = useJson<Meta>('meta.json');
  const { data: fixtures } = useJson<Fixture[]>('fixtures.json');
  const { data: comps } = useJson<Competition[]>('competitions.json');

  const [tz, setTz] = useState<string>(() => localStorage.getItem('omega.tz') || 'Africa/Lagos');
  const [favourites, setFavourites] = useState<string[]>(() => read('omega.favs', []));
  const [saved, setSaved] = useState<string[]>(() => read('omega.saved', []));
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => localStorage.setItem('omega.tz', tz), [tz]);
  useEffect(() => localStorage.setItem('omega.favs', JSON.stringify(favourites)), [favourites]);
  useEffect(() => localStorage.setItem('omega.saved', JSON.stringify(saved)), [saved]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen(true);
      }
      if (e.key === 'Escape') setSearchOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const toggleFavourite = useCallback((team: string) => {
    setFavourites((f) => (f.includes(team) ? f.filter((x) => x !== team) : [...f, team]));
  }, []);
  const toggleSaved = useCallback((id: string) => {
    setSaved((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  }, []);

  const prefs = useMemo(
    () => ({ tz, setTz, favourites, toggleFavourite, saved, toggleSaved }),
    [tz, favourites, saved, toggleFavourite, toggleSaved],
  );

  
  useEffect(() => {
    try {
      const savedPage = localStorage.getItem('omega_page');
      const savedParam = localStorage.getItem('omega_param');
      const currentHash = window.location.hash.replace(/^#\/?/, '');
      if (!currentHash && savedPage && savedPage !== 'dashboard') {
        if (savedPage === 'match' && savedParam) {
          window.location.hash = '#/match/' + encodeURIComponent(savedParam);
        } else {
          window.location.hash = '#/' + savedPage;
        }
      }
    } catch {}
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem('omega_page', page || 'dashboard');
      if (param) localStorage.setItem('omega_param', param);
      else localStorage.removeItem('omega_param');
    } catch {}
  }, [page, param]);

const title = NAV.find((n) => n.id === page)?.label || (page === 'match' ? 'Match centre' : 'Overview');
  const today = fmtDate(new Date().toISOString(), tz);

  return (
    <PrefsCtx.Provider value={prefs}>
      <div className="app">
        <aside className="sidebar">
          <div className="brand" onClick={() => go('dashboard')} style={{ cursor: 'pointer' }}>
            <div className="brand-mark">Ω</div>
            <div className="brand-text">
              <b>Omega Sports</b>
              <span>Football Intelligence 4.0</span>
            </div>
          </div>

          <div className="nav-label">Terminal</div>
          {NAV.slice(0, 4).map((n) => (
            <button key={n.id} className={`nav-item ${page === n.id ? 'active' : ''}`} onClick={() => go(n.id)}>
              <span className="ico">{n.ico}</span>
              {n.label}
            </button>
          ))}
          <div className="nav-label">Intelligence</div>
          {NAV.slice(4, 7).map((n) => (
            <button key={n.id} className={`nav-item ${page === n.id ? 'active' : ''}`} onClick={() => go(n.id)}>
              <span className="ico">{n.ico}</span>
              {n.label}
            </button>
          ))}
          <div className="nav-label">System</div>
          {NAV.slice(7).map((n) => (
            <button key={n.id} className={`nav-item ${page === n.id ? 'active' : ''}`} onClick={() => go(n.id)}>
              <span className="ico">{n.ico}</span>
              {n.label}
            </button>
          ))}

          <div className="sidebar-foot">
            <div className="freshness">
              <span className={`dot ${meta && meta.feeds.ok === meta.feeds.total ? '' : 'warn'}`} />
              {meta ? `Synced ${relTime(meta.generatedAt)}` : 'Loading feeds…'}
            </div>
            <div className="freshness" style={{ marginTop: 6 }}>
              <span className="dot" style={{ background: 'var(--gold)' }} />
              {tzLabel(tz)} time
            </div>
          </div>
        </aside>

        <div className="main">
          <header className="topbar">
            <div>
              <h1>{title}</h1>
              <div className="sub">
                {meta
                  ? `${meta.counts.fixtures.toLocaleString()} fixtures · ${meta.counts.competitions} competitions · ${meta.counts.teams.toLocaleString()} teams · ${meta.counts.finished.toLocaleString()} results`
                  : 'initialising'}
              </div>
            </div>
            <button className="search-trigger" onClick={() => setSearchOpen(true)}>
              ⌕ <span>Search teams, competitions, fixtures</span>
              <kbd>⌘K</kbd>
            </button>
            <select className="tz-select" value={tz} onChange={(e) => setTz(e.target.value)} title="Display timezone">
              {TZ_OPTIONS.map((z) => (
                <option key={z} value={z}>
                  {tzLabel(z)}
                </option>
              ))}
            </select>
          </header>

          <main className="content">
            {page === 'dashboard' && <Dashboard meta={meta} fixtures={fixtures} comps={comps} go={go} />}
            {page === 'fixtures' && <Fixtures fixtures={fixtures} comps={comps} go={go} query={query} />}
            {page === 'match' && param && <Match id={decodeURIComponent(param)} fixtures={fixtures} comps={comps} go={go} />}
            {page === 'live' && <Live fixtures={fixtures} go={go} />}
            {page === 'odds' && <OddsCentre comps={comps} />}
            {page === 'soonest' && <Soonest go={go} />}
            {page === 'streaks' && <Streaks comps={comps} go={go} />}
            {page === 'value' && <BestOdds />}
            {page === 'predictions' && <Predictions />}
            {page === 'value_finder' && <ValueFinder />}
        {page === 'performance' && <PerformanceLab />}
        {page === 'risk' && <RiskIntel />}
        {page === 'research' && <ResearchAssistant />}
        {page === 'global' && <GlobalCoverage />}
        {page === 'multisport' && <MultiSport />}
            {page === 'engine' && <Engine />}
            {page === 'coverage' && <Coverage meta={meta} comps={comps} />}
            <div className="footer-note">
              Ω Global Football Intelligence 4.0 · research terminal (football · basketball · ice hockey). Fixtures and results from
              football-data.co.uk and fixturedownload.com. Prices are genuine bookmaker quotes captured by the
              providers; unavailable markets are labelled, never estimated. Probabilities are model estimates, not
              guarantees. Today: {today}.
            </div>
          </main>
        </div>

        <nav className="mobile-nav">
          {NAV.slice(0, 5).map((n) => (
            <button key={n.id} className={page === n.id ? 'active' : ''} onClick={() => go(n.id)}>
              <span className="ico">{n.ico}</span>
              {n.label.replace(' centre', '')}
            </button>
          ))}
        </nav>

        {searchOpen && (
          <SearchOverlay
            fixtures={fixtures || []}
            comps={comps || []}
            onClose={() => setSearchOpen(false)}
            go={go}
          />
        )}
      </div>
    </PrefsCtx.Provider>
  );
}
