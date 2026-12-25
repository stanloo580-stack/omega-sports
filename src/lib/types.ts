export type Prob1X2 = { h: number; d: number; a: number; over: Record<string, number>; btts: number };

export type Model = {
  p: Prob1X2;
  lh: number;
  la: number;
  conf: 'HIGH' | 'MEDIUM' | 'LOW' | 'INSUFFICIENT';
  sample: number;
  cs: [string, number][];
  hg: number[];
  ag: number[];
  margins?: Record<string, number>;
};

export type StreakTag = { m: string; ml: string; v: string; l: number; t: string };

export type Fixture = {
  id: string;
  c: string;
  cn: string;
  co: string;
  ct: string;
  ko: string;
  h: string;
  a: string;
  hn: string;
  an: string;
  st: 'SCHEDULED' | 'FINISHED' | 'AWAITING' | 'IN_PLAY_WINDOW';
  hg: number | null;
  ag: number | null;
  rd?: string | null;
  vn?: string | null;
  prov?: string;
  mdl: Model;
  has_odds: boolean;
  tags: StreakTag[];
};

export type Competition = {
  id: string;
  name: string;
  country: string;
  continent: string;
  tier: number;
  kind: string;
  providers: string[];
  results: number;
  upcoming: number;
  teams: number;
};

export type ResultRow = {
  id: string;
  c: string;
  ko: string;
  h: string;
  a: string;
  hn: string;
  an: string;
  hg: number;
  ag: number;
  hthg: number | null;
  htag: number | null;
  hx: number | null;
  ax: number | null;
  hs: number | null;
  as: number | null;
  hc: number | null;
  ac: number | null;
  hy: number | null;
  ay: number | null;
  hr: number | null;
  ar: number | null;
  cl: Record<string, { H: number; D: number; A: number }>;
};

export type Movement = { book: string; open: number; close: number; delta: number; pct: number };

export type Selection = {
  sel: string;
  prices: Record<string, number>;
  best: [string, number];
  avg: number;
  implied: number | null;
  movement?: Movement[];
};

export type MarketBlock = {
  k: string;
  label: string;
  line: number | null;
  selections: Selection[];
  overround: number | null;
};

export type OddsBookEntry = {
  ko: string;
  c: string;
  cn: string;
  co: string;
  h: string;
  a: string;
  hg: number | null;
  ag: number | null;
  mk: MarketBlock[];
};

export type Streak = {
  t: string;
  tn: string;
  c: string;
  m: string;
  ml: string;
  v: string;
  l: number;
  n: number;
  start: string | null;
  last: string;
  e: { d: string; c: string; opp: string; v: string; s: string }[];
};

export type Edge = {
  id: string;
  ko: string;
  c: string;
  cn: string;
  co: string;
  h: string;
  a: string;
  market: string;
  label: string;
  sel: string;
  odds: number;
  book: string;
  p: number;
  ev: number;
  implied: number | null;
  conf: string;
  won: boolean | null;
  score: string;
};

export type Provider = {
  name: string;
  role: string;
  licence: string;
  status: string;
  key_required: boolean;
  env?: string;
  covers: string;
};

export type MarketRegistryEntry = {
  k: string;
  label: string;
  available: boolean;
  source?: string;
  books?: string[];
  requires?: string;
};

export type Meta = {
  app: string;
  generatedAt: string;
  displayTimezone: string;
  refDate: string;
  counts: Record<string, number>;
  coverage: { continents: string[]; countries: number; bookmakers: string[]; marketFamilies: number };
  providers: Provider[];
  markets: MarketRegistryEntry[];
  files?: Record<string, number>;
  feeds: { total: number; ok: number; failed: string[] };
};

export type TeamProfile = {
  n: string;
  c: string;
  p: number;
  w: number;
  d: number;
  l: number;
  gf: number;
  ga: number;
  cs: number;
  btts: number;
  o25: number;
  hw: number;
  hd: number;
  hl: number;
  aw: number;
  ad: number;
  al: number;
  form: string[];
  ppg: number;
  gd: number;
};
