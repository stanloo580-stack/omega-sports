export type BestPick = {
  label: string;
  prob: number;
  probPct: number;
  isValue: boolean;
  evPct?: number;
  reason: string;
};

function num(v: any): number | null {
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function bestPick(fx: any): BestPick | null {
  if (!fx || !fx.mdl || !fx.mdl.p) return null;
  const p = fx.mdl.p || {};
  const sport = String(fx.sp || '').toLowerCase();
  const comp = String(fx.c || '').toLowerCase();
  const isBasketball = sport === 'basketball' || comp.includes('basketball');
  const isHockey = sport === 'icehockey' || comp.includes('hockey');

  type Cand = { label: string; prob: number; odd: number | null; reason: string };
  const cands: Cand[] = [];

  const ph = num(p.h) ?? 0;
  const pd = num(p.d) ?? 0;
  const pa = num(p.a) ?? 0;

  const oddsObj = fx.odds || fx.odd || fx.mk || null;
  const oddH = num(oddsObj?.h ?? oddsObj?.home ?? oddsObj?.h1 ?? fx.odd_h);
  const oddD = num(oddsObj?.d ?? oddsObj?.draw ?? oddsObj?.x ?? fx.odd_d);
  const oddA = num(oddsObj?.a ?? oddsObj?.away ?? oddsObj?.a2 ?? fx.odd_a);

  if (isBasketball || isHockey) {
    const homeName = fx.h || fx.hn || 'Home';
    const awayName = fx.a || fx.an || 'Away';
    if (ph >= pa) {
      cands.push({ label: `Home (${homeName})`, prob: ph, odd: oddH, reason: 'Highest moneyline probability' });
    } else {
      cands.push({ label: `Away (${awayName})`, prob: pa, odd: oddA, reason: 'Highest moneyline probability' });
    }
  } else {
    if (ph > 0) cands.push({ label: 'Home Win', prob: ph, odd: oddH, reason: 'Match result model probability' });
    if (pd > 0) cands.push({ label: 'Draw', prob: pd, odd: oddD, reason: 'Match result model probability' });
    if (pa > 0) cands.push({ label: 'Away Win', prob: pa, odd: oddA, reason: 'Match result model probability' });

    const overObj = p.over || {};
    for (const line of ['0.5', '1.5', '2.5', '3.5']) {
      const ov = num(overObj[line]);
      if (ov != null && ov > 0 && ov < 1) {
        if (ov >= 0.5) {
          cands.push({ label: `Over ${line} goals`, prob: ov, odd: null, reason: 'Goals model probability' });
        } else {
          cands.push({ label: `Under ${line} goals`, prob: 1 - ov, odd: null, reason: 'Goals model probability' });
        }
      }
    }

    const btts = num(fx.mdl?.btts ?? p.btts);
    if (btts != null && btts > 0 && btts < 1) {
      if (btts >= 0.5) cands.push({ label: 'BTTS Yes', prob: btts, odd: null, reason: 'BTTS model probability' });
      else cands.push({ label: 'BTTS No', prob: 1 - btts, odd: null, reason: 'BTTS model probability' });
    }
  }

  if (!cands.length) return null;

  let best = cands[0];
  let bestScore = -999;
  let bestEv: number | null = null;
  let bestIsValue = false;

  for (const c of cands) {
    let ev: number | null = null;
    if (c.odd != null && c.odd > 1 && c.prob > 0) {
      ev = (c.prob * c.odd - 1) * 100;
    }
    const score = ev != null && ev > 0 ? 1000 + ev : c.prob * 100;
    if (score > bestScore) {
      bestScore = score;
      best = c;
      bestEv = ev != null && ev > 0 ? ev : null;
      bestIsValue = ev != null && ev > 0;
    }
  }

  return {
    label: best.label,
    prob: best.prob,
    probPct: Math.round(best.prob * 1000) / 10,
    isValue: bestIsValue,
    evPct: bestEv != null ? Math.round(bestEv * 10) / 10 : undefined,
    reason: best.reason + (bestIsValue ? ' — positive expected value vs genuine bookmaker price' : ' — model pick (no positive EV price available)'),
  };
}
