"""The live demo (docs/triage.js) must give the same answers as the Python engine."""

import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from triage import TriageConfig, summarize, triage
from triage.__main__ import DEMO_CONFIG

APP = Path(__file__).parent.parent
DOCS = APP.parent / "docs"
FIELDS = ["brand", "pattern", "classification", "reason", "next_step", "search_terms", "clicks", "orders",
          "campaigns", "campaigns_selling", "campaigns_never_sold", "converting_terms"]
MONEY = ["spend", "no_order_spend", "sales"]

SCRIPT = """
const fs = require('fs');
require(process.argv[1]);
const { rows } = Triage.readReport(fs.readFileSync(process.argv[2], 'utf8'));
const patterns = Triage.triage(rows, JSON.parse(process.argv[3]));
const summary = Object.fromEntries(Triage.CLASSES.map((c) => [c, Triage.totals(patterns.filter((p) => p.classification === c))]));
console.log(JSON.stringify({ patterns: patterns.map(({ rows, terms, ...p }) => p), summary }));
"""


def test_sample_file_is_the_same():
    assert (DOCS / "sample_search_terms.csv").read_bytes() == (APP / "data" / "sample_search_terms.csv").read_bytes()


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
@pytest.mark.parametrize("n", [1, 2, 3])
@pytest.mark.parametrize("min_clicks, conclusive, break_even, target",
                         [(10, 0.05, 0.45, 0.30), (25, 0.01, 0.35, 0.20), (1, 0.10, 0.60, 0.40)])
def test_browser_matches_python(n, min_clicks, conclusive, break_even, target):
    sample = APP / "data" / "sample_search_terms.csv"
    options = {"n": n, "minClicks": min_clicks, "conclusive": conclusive, "breakEven": break_even, "target": target}
    result = subprocess.run(["node", "-e", SCRIPT, str(DOCS / "triage.js"), str(sample), json.dumps(options)],
                            capture_output=True, text=True, encoding="utf-8", check=True)
    browser = json.loads(result.stdout)

    report = pd.read_csv(sample)
    brands = report["brand"].unique()
    cfg = TriageConfig(n=n, min_clicks=min_clicks, conclusive_p=conclusive,
                       break_even_acos={b: break_even for b in brands}, target_acos={b: target for b in brands},
                       protected_words=DEMO_CONFIG["protected_words"])
    python = triage(report, cfg)

    by_key = {(p["brand"], p["pattern"]): p for p in browser["patterns"]}
    assert len(by_key) == len(python) > 0
    for row in python.to_dict("records"):
        other = by_key[(row["brand"], row["pattern"])]
        assert {f: other[f] for f in FIELDS} == {f: row[f] for f in FIELDS}
        for f in MONEY:
            assert other[f] == pytest.approx(row[f])

    for row in summarize(python, report, cfg).to_dict("records"):
        other = browser["summary"][row["classification"]]
        assert (other["patterns"], other["search_terms"]) == (row["patterns"], row["search_terms"])
        assert other["spend"] == pytest.approx(row["spend"], abs=0.01)
        assert other["sales"] == pytest.approx(row["sales"], abs=0.01)
