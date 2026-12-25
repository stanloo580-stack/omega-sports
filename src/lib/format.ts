export const TZ_OPTIONS = [
  'Africa/Lagos',
  'Africa/Accra',
  'Africa/Nairobi',
  'Africa/Johannesburg',
  'Africa/Cairo',
  'Europe/London',
  'Europe/Lisbon',
  'Europe/Madrid',
  'Europe/Paris',
  'Europe/Berlin',
  'Europe/Rome',
  'Europe/Amsterdam',
  'Europe/Istanbul',
  'America/New_York',
  'America/Sao_Paulo',
  'America/Mexico_City',
  'Asia/Dubai',
  'Asia/Kolkata',
  'Asia/Tokyo',
  'Asia/Singapore',
  'Australia/Sydney',
  'UTC',
];

export function tzLabel(tz: string): string {
  const city = tz.split('/').pop() || tz;
  return city.replace(/_/g, ' ');
}

export function fmtTime(iso: string, tz: string): string {
  return new Date(iso).toLocaleTimeString('en-GB', {
    timeZone: tz,
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export function fmtDate(iso: string, tz: string): string {
  return new Date(iso).toLocaleDateString('en-GB', {
    timeZone: tz,
    weekday: 'short',
    day: '2-digit',
    month: 'short',
  });
}

export function fmtDateTime(iso: string, tz: string): string {
  return `${fmtDate(iso, tz)} · ${fmtTime(iso, tz)}`;
}

export function dateKey(iso: string, tz: string): string {
  return new Date(iso).toLocaleDateString('en-CA', { timeZone: tz });
}

export function nowKey(tz: string): string {
  return new Date().toLocaleDateString('en-CA', { timeZone: tz });
}

export function addDaysKey(key: string, days: number): string {
  const d = new Date(`${key}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function pct(v: number | null | undefined, digits = 1): string {
  if (v == null || !Number.isFinite(v)) return '—';
  if (v === null || v === undefined) return '—';
  return v == null ? '—' : `${(v * 100).toFixed(digits)}%`;
}

export function odds(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—';
  return v == null ? '—' : v.toFixed(2);
}

export function num(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined) return '—';
  return v == null ? '—' : v.toFixed(digits);
}

export function relTime(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 90) return 'just now';
  if (diff < 3600) return `${Math.round(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)} h ago`;
  return `${Math.round(diff / 86400)} d ago`;
}

export function countdown(iso: string): string {
  const diff = (new Date(iso).getTime() - Date.now()) / 1000;
  if (diff <= 0) return 'kicked off';
  const h = Math.floor(diff / 3600);
  const m = Math.floor((diff % 3600) / 60);
  if (h >= 24) return `${Math.floor(h / 24)}d ${h % 24}h`;
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

export const BOOK_NAMES: Record<string, string> = {
  B365: 'Bet365',
  BFD: 'Betfair Exchange',
  BFEC: 'Betfair Sportsbook',
  BFE: 'Betfair Sportsbook',
  BV: 'BetVictor',
  BW: 'Bet&Win',
  PP: 'Pinnacle',
  SKB: 'Sportingbet',
  PS: 'Pinnacle',
  Max: 'Market max',
  Avg: 'Market average',
};

export function bookName(code: string): string {
  return BOOK_NAMES[code] || code;
}

export function selLabel(sel: string): string {
  if (sel === 'H') return 'Home';
  if (sel === 'D') return 'Draw';
  if (sel === 'A') return 'Away';
  if (sel === 'O') return 'Over';
  if (sel === 'U') return 'Under';
  return sel;
}

export function flagFor(country: string): string {
  const map: Record<string, string> = {
    England: '🏴', Scotland: '🏴', Wales: '🏴', Ireland: '🇮🇪',
    Spain: '🇪🇸', Italy: '🇮🇹', Germany: '🇩🇪', France: '🇫🇷',
    Netherlands: '🇳🇱', Portugal: '🇵🇹', Belgium: '🇧🇪', Turkey: '🇹🇷',
    Greece: '🇬🇷', Austria: '🇦🇹', Switzerland: '🇨🇭', Denmark: '🇩🇰',
    Norway: '🇳🇴', Sweden: '🇸🇪', Finland: '🇫🇮', Poland: '🇵🇱',
    Romania: '🇷🇴', Russia: '🇷🇺', Argentina: '🇦🇷', Brazil: '🇧🇷',
    Mexico: '🇲🇽', USA: '🇺🇸', Japan: '🇯🇵', China: '🇨🇳',
    Australia: '🇦🇺', Europe: '🇪🇺', World: '🌍', Asia: '🌏',
  };
  return map[country] || '🌐';
}
