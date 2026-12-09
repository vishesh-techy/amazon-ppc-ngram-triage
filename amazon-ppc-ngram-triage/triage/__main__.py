"""Command line: python -m triage data/sample_search_terms.csv"""

import argparse
from pathlib import Path

import pandas as pd

from .engine import TriageConfig, summarize, triage

DEMO_CONFIG = dict(
    break_even_acos={"Indigo Loom": 0.45, "Marigold Home": 0.45},
    target_acos={"Indigo Loom": 0.30, "Marigold Home": 0.30},
    # Own brand names and main product keywords are held: never negated.
    protected_words={"indigo", "loom", "marigold", "home",
                     "tablecloth", "table", "runner", "napkins", "placemats",
                     "quilt", "bedspread", "duvet", "cover", "curtains"},
)


def main() -> None:
    parser = argparse.ArgumentParser(description="N-gram triage of an Amazon search-term report")
    parser.add_argument("report", type=Path, help="CSV with brand, campaign, search_term, clicks, spend, orders, sales")
    parser.add_argument("--n", type=int, default=1, help="words per pattern (default 1)")
    parser.add_argument("--out", type=Path, default=Path("outputs/patterns.csv"))
    args = parser.parse_args()

    report = pd.read_csv(args.report)
    cfg = TriageConfig(n=args.n, **DEMO_CONFIG)
    patterns = triage(report, cfg)
    summary = summarize(patterns, report, cfg)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    patterns.to_csv(args.out, index=False)

    pd.set_option("display.width", 160)
    print(summary.to_string(index=False))
    print("\nTop waste patterns by spend with no orders:\n")
    waste = patterns[patterns["classification"].str.startswith("Waste")].head(10)
    print(waste[["brand", "pattern", "search_terms", "clicks", "spend", "no_order_spend", "orders",
                 "classification", "next_step"]].to_string(index=False))
    print(f"\nAll {len(patterns):,} patterns written to {args.out}")


if __name__ == "__main__":
    main()
