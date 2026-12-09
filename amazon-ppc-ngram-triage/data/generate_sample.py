"""Generate a fake Sponsored Products search-term report.

Everything here is invented: two fictional home-textile brands, made-up
campaigns and simulated clicks and orders. No real company data is used.
Some words are planted to behave badly (for example "disposable" never sells,
a competitor's brand name sells at a loss) so the triage has something to find.

    python data/generate_sample.py            # writes data/sample_search_terms.csv
"""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7

BRANDS = {
    # brand: (product types, average order value in $)
    "Indigo Loom": (["tablecloth", "table runner", "napkins", "placemats"], 42.0),
    "Marigold Home": (["quilt", "bedspread", "duvet cover", "curtains"], 68.0),
}

GOOD_WORDS = ["block print", "cotton", "floral", "hand printed", "boho", "indian", "farmhouse",
              "rectangle", "round", "king", "queen", "60x90", "linen", "white", "blue", "pink"]

# word -> (conversion multiplier, cost-per-click multiplier)
PLANTED = {
    "disposable": (0.0, 1.0),
    "plastic": (0.0, 1.0),
    "vinyl": (0.08, 1.0),
    "wrinkle": (0.0, 1.1),
    "polyester": (0.25, 1.0),
    "kids": (0.3, 0.9),
    "cedar lane": (0.35, 1.8),   # a competitor's brand name: sells, but at a loss
    "quilted": (0.5, 1.3),
    "waterproof": (0.15, 1.0),
}

RARE_WORDS = ["scalloped", "tassel", "ombre", "gingham", "paisley", "ikat", "mughal", "jaipur"]
OWN_BRAND_WORDS = {"Indigo Loom": "indigo loom", "Marigold Home": "marigold home"}

BASE_CVR = 0.075


def make_terms(rng: random.Random, brand: str, products: list[str]) -> list[str]:
    terms = set()
    for product in products:
        for _ in range(180):
            words = rng.sample(GOOD_WORDS, k=rng.choice([0, 1, 1, 2]))
            roll = rng.random()
            if roll < 0.15:
                words.append(rng.choice(list(PLANTED)))
            elif roll < 0.22:
                words.append(rng.choice(RARE_WORDS))   # long tail: too few clicks to judge
            elif roll < 0.25:
                words.append(OWN_BRAND_WORDS[brand])
            rng.shuffle(words)
            terms.add(" ".join(words + [product]).strip())
    return sorted(terms)


def main(out: Path) -> pd.DataFrame:
    rng = random.Random(SEED)
    np_rng = np.random.default_rng(SEED)
    rows = []
    for brand, (products, aov) in BRANDS.items():
        campaigns = [f"{brand} | {p.title()} | {kind}" for p in products for kind in ("Auto", "Broad", "Phrase")]
        for term in make_terms(rng, brand, products):
            cvr_mult, cpc_mult = 1.0, 1.0
            rare = any(w in term for w in RARE_WORDS)
            for word, (cm, pm) in PLANTED.items():
                if word in term:
                    cvr_mult, cpc_mult = min(cvr_mult, cm), max(cpc_mult, pm)
            product = next(p for p in products if term.endswith(p))
            own = [c for c in campaigns if f"| {product.title()} |" in c]
            for campaign in rng.sample(own, k=rng.choice([1, 1, 2, 3])):
                clicks = int(np_rng.integers(1, 4)) if rare else int(np_rng.lognormal(mean=1.6, sigma=1.0))
                if clicks == 0:
                    continue
                cpc = float(np_rng.uniform(0.45, 0.95)) * cpc_mult
                orders = int(np_rng.binomial(clicks, BASE_CVR * cvr_mult))
                sales = round(sum(np_rng.normal(aov, aov * 0.15) for _ in range(orders)), 2)
                rows.append({
                    "brand": brand,
                    "campaign": campaign,
                    "search_term": term,
                    "impressions": clicks * int(np_rng.integers(40, 120)),
                    "clicks": clicks,
                    "spend": round(clicks * cpc, 2),
                    "orders": orders,
                    "sales": max(sales, 0.0),
                })
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    return df


if __name__ == "__main__":
    path = Path(__file__).with_name("sample_search_terms.csv")
    data = main(path)
    print(f"Wrote {len(data):,} rows, {data['search_term'].nunique():,} search terms, "
          f"{data['campaign'].nunique()} campaigns to {path}")
