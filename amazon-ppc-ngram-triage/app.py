"""Streamlit demo: streamlit run app.py"""

from pathlib import Path

import pandas as pd
import streamlit as st

from triage import CLASS_ORDER, TriageConfig, summarize, triage
from triage.__main__ import DEMO_CONFIG

SAMPLE = Path(__file__).parent / "data" / "sample_search_terms.csv"

st.set_page_config(page_title="PPC n-gram triage", page_icon="🔎", layout="wide")
st.title("Amazon PPC n-gram triage")
st.caption(
    "Splits every search term into word patterns, adds up their performance and gives each one a next step. "
    "**Simulation:** this runs on a fake report for two fictional brands. The real version runs inside "
    "Ridhi Block Print's internal ERP on company data, which stays private. Upload your own search-term CSV to try it."
)

with st.sidebar:
    st.header("Rules")
    n = st.radio("Words per pattern", [1, 2], horizontal=True)
    break_even = st.slider("Break-even ACoS", 0.10, 0.80, 0.45, 0.01)
    target = st.slider("Target ACoS", 0.05, 0.60, 0.30, 0.01)
    min_clicks = st.number_input("Minimum clicks to judge", 1, 100, 10)
    conclusive = st.select_slider("Call 0 orders waste when its chance is below",
                                  options=[0.001, 0.005, 0.01, 0.05, 0.10], value=0.05,
                                  format_func=lambda p: f"{p:.1%}")
    upload = st.file_uploader("Your search-term report (CSV)", type="csv",
                              help="Columns: brand, campaign, search_term, clicks, spend, orders, sales")

report = pd.read_csv(upload) if upload else pd.read_csv(SAMPLE)
brands = report["brand"].unique() if "brand" in report else []
cfg = TriageConfig(
    n=n,
    min_clicks=int(min_clicks),
    conclusive_p=conclusive,
    break_even_acos={b: break_even for b in brands},
    target_acos={b: target for b in brands},
    protected_words=DEMO_CONFIG["protected_words"] if not upload else set(),
)

try:
    patterns = triage(report, cfg)
except ValueError as e:
    st.error(str(e))
    st.stop()
summary = summarize(patterns, report, cfg).set_index("classification")

cols = st.columns(5)
labels = {
    "Waste · no sales": "Negate where it never sells",
    "Waste · over break-even": "Negate or lower bids",
    "Winner": "Harvest the best term",
    "Mixed": "Watch",
    "Needs data": "Wait for more clicks",
}
for col, (cls, hint) in zip(cols, labels.items()):
    s = summary.loc[cls]
    money = f"${s['sales']:,.0f} sales" if cls == "Winner" else f"${s['spend']:,.0f} spend"
    col.metric(cls, f"{int(s['patterns'])} patterns")
    col.caption(f"{money} in {int(s['search_terms'])} search terms  \n**{hint} →**")

choice = st.multiselect("Show", CLASS_ORDER, default=["Waste · no sales", "Waste · over break-even"])
view = patterns[patterns["classification"].isin(choice)]
st.dataframe(
    view[["brand", "pattern", "classification", "reason", "search_terms", "clicks", "spend",
          "no_order_spend", "sales", "orders", "acos", "cvr", "campaigns", "next_step"]],
    hide_index=True,
    width="stretch",
    column_config={
        "reason": st.column_config.TextColumn(width="large"),
        "spend": st.column_config.NumberColumn(format="$%.2f"),
        "no_order_spend": st.column_config.NumberColumn("No-order spend", format="$%.2f"),
        "sales": st.column_config.NumberColumn(format="$%.2f"),
        "acos": st.column_config.NumberColumn("ACoS", format="percent"),
        "cvr": st.column_config.NumberColumn("CVR", format="percent"),
    },
)
st.download_button("Download all patterns (CSV)", patterns.to_csv(index=False), "patterns.csv", "text/csv")
