"""N-gram triage for Amazon Sponsored Products search-term reports.

A search-term report has thousands of rows, and waste rarely sits in one row.
It hides in a word that repeats across many search terms and campaigns
("wrinkle", "disposable", a competitor's brand name). This module splits every
search term into word patterns (n-grams), adds up their performance and sorts
each pattern into one clear next step.

Classes
-------
Waste · no sales       enough clicks that zero orders is very unlikely to be bad luck
Waste · over break-even  sells, but the ads cost more than the margin allows
Winner                 at or under the target ACoS with enough orders: harvest it
Mixed                  between target and break-even, or too few orders to judge
Needs data             fewer than ``min_clicks`` clicks, or zero orders that are not conclusive yet
Hold                   contains a protected word (a main keyword or your own brand/product): never negated
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

REQUIRED_COLUMNS = ["brand", "campaign", "search_term", "clicks", "spend", "orders", "sales"]

WASTE_NO_SALES = "Waste · no sales"
WASTE_OVER_BE = "Waste · over break-even"
WINNER = "Winner"
MIXED = "Mixed"
NEEDS_DATA = "Needs data"
PROTECTED = "Hold"

CLASS_ORDER = [WASTE_NO_SALES, WASTE_OVER_BE, WINNER, MIXED, NEEDS_DATA, PROTECTED]


@dataclass
class TriageConfig:
    """Rules for the triage. Defaults mirror the ones used in production."""

    n: int = 1                     # words per pattern (1 = single words, 2 = word pairs)
    min_terms: int = 2             # a pattern must appear in at least this many search terms
    min_clicks: int = 10           # below this, nothing is judged
    conclusive_p: float = 0.05     # zero orders is "waste" when its chance is below this
    min_winner_orders: int = 3     # a winner needs at least this many orders
    break_even_acos: dict[str, float] = field(default_factory=dict)  # per brand, e.g. {"Indigo Loom": 0.45}
    target_acos: dict[str, float] = field(default_factory=dict)      # per brand; optional
    default_break_even_acos: float = 0.45
    protected_words: set[str] = field(default_factory=set)
    stop_words: set[str] = field(default_factory=lambda: {"for", "and", "the", "a", "of", "with", "in", "x"})


def tokenize(term: str) -> list[str]:
    """Lowercase a search term and split it into words."""
    return re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", str(term).lower())


def ngrams(term: str, n: int, stop_words: set[str] | None = None) -> set[str]:
    """Return the distinct n-word patterns in a search term.

    A set, so a search term counts once for every pattern it holds,
    even if the pattern repeats inside it.
    """
    words = tokenize(term)
    if stop_words and n == 1:
        words = [w for w in words if w not in stop_words]
    return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}


def _pct(p: float) -> str:
    return "<0.1%" if 0 < p < 0.001 else f"{p:.1%}"


def _orders(n: float) -> str:
    n = int(n)
    return f"{n} order" if n == 1 else f"{n} orders"


def _campaigns(n: float) -> str:
    n = int(n)
    return f"{n} campaign" if n == 1 else f"{n} campaigns"


def chance_of_zero_orders(clicks: float, cvr: float) -> float:
    """Probability of getting 0 orders in ``clicks`` clicks if the pattern
    converted like the rest of the brand: (1 - cvr) ** clicks."""
    if cvr <= 0:
        return 1.0
    return (1.0 - cvr) ** clicks


def validate(report: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED_COLUMNS if c not in report.columns]
    if missing:
        raise ValueError(f"Search-term report is missing columns: {', '.join(missing)}")
    df = report[REQUIRED_COLUMNS].copy()
    for col in ["clicks", "spend", "orders", "sales"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    df["search_term"] = df["search_term"].astype(str).str.strip().str.lower()
    return df


def brand_cvr(df: pd.DataFrame) -> dict[str, float]:
    """Conversion rate (orders / clicks) of each brand, used as the baseline."""
    g = df.groupby("brand")[["orders", "clicks"]].sum()
    return (g["orders"] / g["clicks"].where(g["clicks"] > 0)).fillna(0).to_dict()


def explode_patterns(df: pd.DataFrame, cfg: TriageConfig) -> pd.DataFrame:
    """One row per (search-term row, pattern)."""
    out = df.copy()
    out["pattern"] = out["search_term"].map(lambda t: sorted(ngrams(t, cfg.n, cfg.stop_words)))
    out = out.explode("pattern").dropna(subset=["pattern"])
    return out


def triage(report: pd.DataFrame, cfg: TriageConfig | None = None) -> pd.DataFrame:
    """Classify every word pattern in a search-term report.

    Returns one row per (brand, pattern) with totals, a class, a plain-English
    reason and the next step.
    """
    cfg = cfg or TriageConfig()
    df = validate(report)
    cvr_by_brand = brand_cvr(df)
    rows = explode_patterns(df, cfg)
    rows["no_order_spend"] = rows["spend"].where(rows["orders"] == 0, 0.0)

    keys = ["brand", "pattern"]
    agg = rows.groupby(keys).agg(
        search_terms=("search_term", "nunique"),
        clicks=("clicks", "sum"),
        spend=("spend", "sum"),
        no_order_spend=("no_order_spend", "sum"),
        sales=("sales", "sum"),
        orders=("orders", "sum"),
        campaigns=("campaign", "nunique"),
    )
    converting = rows[rows["orders"] > 0].groupby(keys)["search_term"].nunique()
    agg["converting_terms"] = converting.reindex(agg.index).fillna(0).astype(int)
    agg = agg[agg["search_terms"] >= cfg.min_terms].reset_index()

    # Which campaigns sell this pattern and which never do.
    by_campaign = rows.groupby(keys + ["campaign"])["orders"].sum().reset_index()
    selling = by_campaign[by_campaign["orders"] > 0].groupby(keys)["campaign"].nunique()
    never = by_campaign[by_campaign["orders"] == 0].groupby(keys)["campaign"].nunique()
    agg["campaigns_selling"] = agg.set_index(keys).index.map(selling).fillna(0).astype(int)
    agg["campaigns_never_sold"] = agg.set_index(keys).index.map(never).fillna(0).astype(int)

    # Best converting search term for each pattern (for "harvest").
    best = (
        rows[rows["orders"] > 0]
        .groupby(keys + ["search_term"])[["orders", "spend", "sales"]].sum()
        .reset_index()
        .sort_values(["orders", "sales"], ascending=False)
        .drop_duplicates(keys)
        .set_index(keys)["search_term"]
    )
    agg["best_term"] = agg.set_index(keys).index.map(best)

    agg["acos"] = (agg["spend"] / agg["sales"].where(agg["sales"] > 0))
    agg["cvr"] = (agg["orders"] / agg["clicks"].where(agg["clicks"] > 0)).fillna(0)

    results = agg.apply(lambda r: _classify(r, cfg, cvr_by_brand), axis=1, result_type="expand")
    agg[["classification", "reason", "next_step"]] = results
    agg["_order"] = agg["classification"].map({c: i for i, c in enumerate(CLASS_ORDER)})
    agg = agg.sort_values(["_order", "no_order_spend", "spend"], ascending=[True, False, False])
    return agg.drop(columns="_order").reset_index(drop=True)


def _classify(r: pd.Series, cfg: TriageConfig, cvr_by_brand: dict[str, float]) -> tuple[str, str, str]:
    brand = r["brand"]
    break_even = cfg.break_even_acos.get(brand, cfg.default_break_even_acos)
    target = cfg.target_acos.get(brand)
    words = set(str(r["pattern"]).split())

    if words & cfg.protected_words:
        return PROTECTED, "Main keyword or own product, so it is never negated.", "Hold"

    if r["clicks"] < cfg.min_clicks:
        return NEEDS_DATA, f"Only {int(r['clicks'])} clicks; needs {cfg.min_clicks}+ to judge.", "Wait for more clicks"

    if r["orders"] == 0:
        cvr = cvr_by_brand.get(brand, 0)
        p = chance_of_zero_orders(r["clicks"], cvr)
        if p < cfg.conclusive_p:
            reason = (
                f"0 orders in {int(r['clicks'])} clicks: only {_pct(p)} chance of that "
                f"at the brand's {cvr:.1%} conversion rate."
            )
            return WASTE_NO_SALES, reason, f"Negate in {_campaigns(r['campaigns_never_sold'])}"
        reason = f"0 orders in {int(r['clicks'])} clicks, but a {_pct(p)} chance that is just bad luck."
        return NEEDS_DATA, reason, "Wait for more clicks"

    acos = r["acos"]
    if acos > break_even:
        reason = f"ACoS {acos:.1%} is over the {break_even:.1%} break-even on {_orders(r['orders'])}."
        if r["campaigns_never_sold"] > 0:
            step = (
                f"Negate in {_campaigns(r['campaigns_never_sold'])} where it never sold; "
                f"lower bids in {int(r['campaigns_selling'])} where it sells"
            )
        else:
            step = f"Lower bids in {_campaigns(r['campaigns_selling'])}"
        return WASTE_OVER_BE, reason, step

    if target is not None and acos <= target and r["orders"] >= cfg.min_winner_orders:
        reason = f"ACoS {acos:.1%} is at or under the {target:.1%} target on {_orders(r['orders'])}."
        return WINNER, reason, f'Harvest "{r["best_term"]}" as an exact keyword'

    if target is None:
        reason = f"Has orders at ACoS {acos:.1%}; no target set, so not judged."
    elif r["orders"] < cfg.min_winner_orders:
        reason = f"ACoS {acos:.1%} but only {_orders(r['orders'])} so far."
    else:
        reason = f"ACoS {acos:.1%} is between the {target:.1%} target and {break_even:.1%} break-even."
    return MIXED, reason, "Watch"


def summarize(patterns: pd.DataFrame, report: pd.DataFrame, cfg: TriageConfig | None = None) -> pd.DataFrame:
    """Headline numbers per class. Each search term is counted once per class,
    so spend is not double-counted when a term holds several patterns."""
    cfg = cfg or TriageConfig()
    df = validate(report)
    rows = explode_patterns(df, cfg).merge(
        patterns[["brand", "pattern", "classification"]], on=["brand", "pattern"]
    )
    out = []
    for cls in CLASS_ORDER:
        if cls == PROTECTED:
            continue  # nearly every term holds a protected word; totals would mislead
        sub = patterns[patterns["classification"] == cls]
        terms = rows[rows["classification"] == cls].drop_duplicates(["brand", "campaign", "search_term"])
        out.append(
            {
                "classification": cls,
                "patterns": len(sub),
                "search_terms": terms["search_term"].nunique(),
                "spend": round(terms["spend"].sum(), 2),
                "sales": round(terms["sales"].sum(), 2),
            }
        )
    return pd.DataFrame(out)
