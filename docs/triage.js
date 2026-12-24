/*
 * The triage from triage/engine.py, rewritten in JavaScript so the live demo
 * runs in the browser. Python stays the original: tests/test_browser_demo.py
 * runs both on the sample report and fails if any pattern comes out different.
 */
(function (root) {
  'use strict';

  const REQUIRED = ['brand', 'campaign', 'search_term', 'clicks', 'spend', 'orders', 'sales'];
  const CLASSES = ['Waste · no sales', 'Waste · over break-even', 'Winner', 'Mixed', 'Needs data', 'Hold'];
  const [NO_SALES, OVER, WINNER, MIXED, NEEDS, HOLD] = CLASSES;
  const DEFAULTS = {
    n: 1, minTerms: 2, minClicks: 10, conclusive: 0.05, minWinnerOrders: 3, breakEven: 0.45, target: 0.3,
    protectedWords: ['indigo', 'loom', 'marigold', 'home', 'tablecloth', 'table', 'runner', 'napkins', 'placemats', 'quilt', 'bedspread', 'duvet', 'cover', 'curtains'],
    stopWords: ['for', 'and', 'the', 'a', 'of', 'with', 'in', 'x'],
  };

  function parseCsv(text) {
    const rows = [];
    let row = [], cell = '', quoted = false;
    text = text.replace(/^\uFEFF/, '');
    for (let i = 0; i < text.length; i += 1) {
      const c = text[i];
      if (quoted) {
        if (c === '"' && text[i + 1] === '"') { cell += '"'; i += 1; } else if (c === '"') quoted = false; else cell += c;
      } else if (c === '"') quoted = true;
      else if (c === ',') { row.push(cell); cell = ''; }
      else if (c === '\n') { row.push(cell); rows.push(row); row = []; cell = ''; }
      else if (c !== '\r') cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    return rows.filter((r) => r.some((v) => v.trim()));
  }

  /** CSV text to clean rows. `unreadable` counts cells that were not numbers. */
  function readReport(text) {
    const [head = [], ...body] = parseCsv(text);
    const names = head.map((h) => h.trim().toLowerCase());
    const missing = REQUIRED.filter((c) => !names.includes(c));
    if (missing.length) throw new Error(`The CSV is missing these columns: ${missing.join(', ')}.`);
    const at = Object.fromEntries(REQUIRED.map((c) => [c, names.indexOf(c)]));
    let unreadable = 0;
    const number = (value) => {
      const n = Number(String(value ?? '').trim());
      if (Number.isFinite(n)) return n;
      unreadable += 1;
      return 0;
    };
    const rows = body.map((r) => ({
      brand: (r[at.brand] || '').trim(), campaign: (r[at.campaign] || '').trim(),
      term: (r[at.search_term] || '').trim().toLowerCase(),
      clicks: number(r[at.clicks]), spend: number(r[at.spend]), orders: number(r[at.orders]), sales: number(r[at.sales]),
    })).filter((r) => r.brand && r.term);
    if (!rows.length) throw new Error('The CSV has no rows with a brand and a search term.');
    return { rows, unreadable };
  }

  const tokenize = (term) => term.toLowerCase().match(/[a-z0-9]+(?:[-'][a-z0-9]+)*/g) || [];

  /** Distinct n-word patterns, so a search term counts once for each. */
  function ngrams(term, n, stopWords) {
    let words = tokenize(term);
    if (n === 1) words = words.filter((w) => !stopWords.includes(w));
    const found = new Set();
    for (let i = 0; i + n <= words.length; i += 1) found.add(words.slice(i, i + n).join(' '));
    return found;
  }

  const percent = (p) => `${(p * 100).toFixed(1)}%`;
  const chance = (p) => (p > 0 && p < 0.001 ? '<0.1%' : percent(p));
  const count = (n, word) => `${Math.trunc(n)} ${word}${Math.trunc(n) === 1 ? '' : 's'}`;
  const order = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  function triage(rows, options) {
    const cfg = { ...DEFAULTS, ...options };
    const brands = {};
    for (const r of rows) {
      const b = (brands[r.brand] ||= { orders: 0, clicks: 0 });
      b.orders += r.orders; b.clicks += r.clicks;
    }

    const groups = new Map();
    for (const r of rows) {
      for (const pattern of ngrams(r.term, cfg.n, cfg.stopWords)) {
        const key = `${r.brand}\u0000${pattern}`;
        if (!groups.has(key)) groups.set(key, { brand: r.brand, pattern, rows: [] });
        groups.get(key).rows.push(r);
      }
    }

    const sum = (list, field) => list.reduce((total, r) => total + r[field], 0);
    const out = [];
    for (const g of groups.values()) {
      const terms = new Map();
      const campaigns = new Map();
      for (const r of g.rows) {
        campaigns.set(r.campaign, (campaigns.get(r.campaign) || 0) + r.orders);
        if (!terms.has(r.term)) terms.set(r.term, { term: r.term, clicks: 0, spend: 0, orders: 0, sales: 0, converts: false });
        const t = terms.get(r.term);
        t.clicks += r.clicks; t.spend += r.spend; t.orders += r.orders; t.sales += r.sales;
        if (r.orders > 0) t.converts = true;
      }
      if (terms.size < cfg.minTerms) continue;
      const list = [...terms.values()];
      const selling = [...campaigns.values()].filter((o) => o > 0).length;
      const p = {
        brand: g.brand, pattern: g.pattern, terms: list, rows: g.rows, search_terms: terms.size,
        clicks: sum(g.rows, 'clicks'), spend: sum(g.rows, 'spend'), sales: sum(g.rows, 'sales'), orders: sum(g.rows, 'orders'),
        no_order_spend: sum(g.rows.filter((r) => r.orders === 0), 'spend'),
        campaigns: campaigns.size, campaigns_selling: selling, campaigns_never_sold: [...campaigns.values()].filter((o) => o === 0).length,
        converting_terms: list.filter((t) => t.converts).length,
      };
      p.best_term = list.filter((t) => t.converts).sort((a, b) => b.orders - a.orders || b.sales - a.sales || order(a.term, b.term))[0]?.term;
      p.acos = p.sales > 0 ? p.spend / p.sales : null;
      p.cvr = p.clicks > 0 ? p.orders / p.clicks : 0;
      const b = brands[p.brand];
      [p.classification, p.reason, p.next_step] = classify(p, cfg, b.clicks > 0 ? b.orders / b.clicks : 0);
      out.push(p);
    }
    return out.sort((a, b) => CLASSES.indexOf(a.classification) - CLASSES.indexOf(b.classification)
      || b.no_order_spend - a.no_order_spend || b.spend - a.spend || order(a.brand, b.brand) || order(a.pattern, b.pattern));
  }

  function classify(p, cfg, brandCvr) {
    if (p.pattern.split(' ').some((w) => cfg.protectedWords.includes(w))) return [HOLD, 'Main keyword or own product, so it is never negated.', 'Hold'];
    if (p.clicks < cfg.minClicks) return [NEEDS, `Only ${Math.trunc(p.clicks)} clicks; needs ${cfg.minClicks}+ to judge.`, 'Wait for more clicks'];

    if (p.orders === 0) {
      // If this pattern converted like the rest of the brand, how likely is zero orders?
      const luck = brandCvr <= 0 ? 1 : (1 - brandCvr) ** p.clicks;
      if (luck < cfg.conclusive) {
        return [NO_SALES, `0 orders in ${Math.trunc(p.clicks)} clicks: only ${chance(luck)} chance of that at the brand's ${percent(brandCvr)} conversion rate.`, `Negate in ${count(p.campaigns_never_sold, 'campaign')}`];
      }
      return [NEEDS, `0 orders in ${Math.trunc(p.clicks)} clicks, but a ${chance(luck)} chance that is just bad luck.`, 'Wait for more clicks'];
    }

    if (p.acos === null || p.acos > cfg.breakEven) {
      const step = p.campaigns_never_sold > 0
        ? `Negate in ${count(p.campaigns_never_sold, 'campaign')} where it never sold; lower bids in ${p.campaigns_selling} where it sells`
        : `Lower bids in ${count(p.campaigns_selling, 'campaign')}`;
      return [OVER, p.acos === null ? `${count(p.orders, 'order')} but no sales value in the report.` : `ACoS ${percent(p.acos)} is over the ${percent(cfg.breakEven)} break-even on ${count(p.orders, 'order')}.`, step];
    }
    if (p.acos <= cfg.target && p.orders >= cfg.minWinnerOrders) {
      return [WINNER, `ACoS ${percent(p.acos)} is at or under the ${percent(cfg.target)} target on ${count(p.orders, 'order')}.`, `Harvest "${p.best_term}" as an exact keyword`];
    }
    if (p.orders < cfg.minWinnerOrders) return [MIXED, `ACoS ${percent(p.acos)} but only ${count(p.orders, 'order')} so far.`, 'Watch'];
    return [MIXED, `ACoS ${percent(p.acos)} is between the ${percent(cfg.target)} target and ${percent(cfg.breakEven)} break-even.`, 'Watch'];
  }

  /** Totals for a set of patterns. Each search-term row is counted once. */
  function totals(patterns) {
    const rows = new Set(patterns.flatMap((p) => p.rows));
    const all = [...rows];
    return {
      patterns: patterns.length, search_terms: new Set(all.map((r) => r.term)).size,
      spend: all.reduce((s, r) => s + r.spend, 0), sales: all.reduce((s, r) => s + r.sales, 0),
    };
  }

  root.Triage = { CLASSES, DEFAULTS, readReport, tokenize, ngrams, triage, totals };
})(globalThis);
