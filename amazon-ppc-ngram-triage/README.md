# Demo code: Amazon PPC n-gram triage (simulation)

The full case study is in the [main README](../README.md).

This folder is a **simulation**: a clean-room rebuild of the search-term triage I designed at Ridhi Block Print, running on a fake report for two fictional brands. The real version runs inside the company's internal ERP on company data, which stays private.

```bash
pip install -r requirements.txt
streamlit run app.py                                 # interactive demo
python -m triage data/sample_search_terms.csv        # command line, 1-word patterns
python -m triage data/sample_search_terms.csv --n 2  # 2-word patterns
pytest                                               # tests
```

```
triage/engine.py          the triage: n-grams, classes, reasons, next steps
data/generate_sample.py   builds the fake search-term report
app.py                    Streamlit demo
tests/                    tests
docs/images/              screenshots used in the case study
```
