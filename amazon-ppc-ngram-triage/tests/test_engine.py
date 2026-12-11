import math

import pandas as pd
import pytest

from triage import TriageConfig, chance_of_zero_orders, ngrams, triage
from triage.engine import MIXED, NEEDS_DATA, PROTECTED, WASTE_NO_SALES, WASTE_OVER_BE, WINNER


def row(term, campaign="C1", clicks=10, spend=10.0, orders=0, sales=0.0, brand="B"):
    return dict(brand=brand, campaign=campaign, search_term=term, clicks=clicks,
                spend=spend, orders=orders, sales=sales)


def classify(rows, **cfg):
    out = triage(pd.DataFrame(rows), TriageConfig(**cfg))
    return out.set_index("pattern")


def test_ngrams_counts_each_pattern_once_per_term():
    assert ngrams("Blue blue cotton quilt", 1) == {"blue", "cotton", "quilt"}
    assert ngrams("block print cotton quilt", 2) == {"block print", "print cotton", "cotton quilt"}


def test_chance_of_zero_orders_matches_production_example():
    # From the production ERP screen: 0 orders in 85 clicks at a 7.2% brand conversion rate -> about 0.2%
    p = chance_of_zero_orders(85, 0.072)
    assert math.isclose(p, 0.0017, abs_tol=0.0002)


def test_no_sales_is_waste_only_when_conclusive():
    rows = [
        # brand baseline: 10% conversion
        row("cotton quilt", clicks=400, orders=40, sales=2000, spend=400),
        row("cotton quilt king", clicks=100, orders=10, sales=500, spend=100),
        # "plastic": 60 clicks, 0 orders -> 0.9^60 = 0.18% -> waste
        row("plastic quilt", clicks=30), row("plastic cover", clicks=30),
        # "vinyl": 20 clicks, 0 orders -> 0.9^20 = 12% -> not conclusive yet
        row("vinyl quilt", clicks=10), row("vinyl cover", clicks=10),
    ]
    out = classify(rows, target_acos={"B": 0.3})
    assert out.loc["plastic", "classification"] == WASTE_NO_SALES
    assert out.loc["vinyl", "classification"] == NEEDS_DATA


def test_too_few_clicks_is_never_judged():
    out = classify([row("ikat quilt", clicks=3), row("ikat cover", clicks=4)])
    assert out.loc["ikat", "classification"] == NEEDS_DATA


def test_over_break_even_negates_only_where_it_never_sold():
    rows = [
        row("quilted cover", campaign="A", clicks=50, spend=60, orders=2, sales=100),  # sells here
        row("quilted quilt", campaign="B", clicks=30, spend=30, orders=0),             # never sells here
    ]
    out = classify(rows, break_even_acos={"B": 0.45})
    r = out.loc["quilted"]
    assert r["classification"] == WASTE_OVER_BE  # ACoS 90%
    assert r["campaigns_never_sold"] == 1 and r["campaigns_selling"] == 1
    assert r["next_step"].startswith("Negate in 1 campaign where it never sold")


def test_winner_and_mixed():
    rows = [
        row("boho quilt", clicks=100, spend=40, orders=5, sales=200),   # ACoS 20%
        row("boho cover", clicks=100, spend=40, orders=5, sales=200),
        row("king quilt", clicks=100, spend=70, orders=5, sales=200),   # ACoS 35%
        row("king cover", clicks=100, spend=70, orders=5, sales=200),
    ]
    out = classify(rows, target_acos={"B": 0.30}, break_even_acos={"B": 0.45})
    assert out.loc["boho", "classification"] == WINNER
    assert out.loc["king", "classification"] == MIXED


def test_protected_words_are_never_negated():
    rows = [row("marigold quilt", clicks=200), row("marigold cover", clicks=200)]
    out = classify(rows, protected_words={"marigold"})
    assert out.loc["marigold", "classification"] == PROTECTED


def test_missing_columns_raise_a_clear_error():
    with pytest.raises(ValueError, match="missing columns"):
        triage(pd.DataFrame([{"search_term": "x"}]))
