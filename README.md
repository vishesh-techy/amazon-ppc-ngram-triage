# Amazon PPC n-gram triage

**Finding the ad spend that hides in single words, and turning it into one clear next step.**

A case study from my work as an IT Trainee at a home-textile company that sells on Amazon. Company and brand names are left out on purpose.

> **What's real and what's simulated**
> - **Real:** the triage I designed, running inside the company's internal ERP on live ad data, and the results below. The screenshots are real, shared with the company's permission, with sensitive details blurred.
> - **Simulated:** the code and data in this repo. The production code and data belong to the company, and I don't publish them because protecting the company's data matters more than a portfolio. So I rebuilt the same logic from scratch on a fake report for two fictional brands, to show how it works without exposing anything confidential.

![The n-gram triage screen in the company's internal ERP](amazon-ppc-ngram-triage/docs/images/ngram-triage.png)
<sub>The triage screen in our internal ERP. Real data, shared with the company's permission. ERP and brand names blurred.</sub>

---

## The problem

The company runs Amazon Sponsored Products ads for two brands: **600+ campaigns, about $9,000 a day in ad spend and 19,000+ customer search terms.**

Nobody can review 19,000 rows by hand, and the waste rarely sits in one row. It hides in a **word that repeats across many search terms and campaigns**:

- "wrinkle" appeared in 67 search terms across 9 campaigns. It took 85 clicks and $103 of spend and sold nothing.
- Another brand's name, typed as a search term, cost **$458.72 for $375.47 in sales** (ROAS 0.82). Each row looks small; added up, they don't.

![A single search term spending more than it earns, in Amazon Ads](amazon-ppc-ngram-triage/docs/images/amazon-ads-search-term.png)
<sub>Amazon Ads console. Campaign name blurred.</sub>

## What I did

1. **Learned how the PPC team actually decides.** I spent over a month inside live campaigns: launching them, adding keywords and setting exact and phrase negatives, before writing a single requirement.
2. **Designed the triage.** I set the classes, the rules behind each one and the next step each class leads to (below).
3. **Ran user acceptance testing with the Senior PPC Manager.** I sat with him as he used the first version, noted every place he hesitated and changed the screen until the team used it instead of their spreadsheets.

## How the triage works

Every search term is split into word patterns (n-grams). A search term counts once for every pattern it holds, and a pattern needs at least two search terms. Each pattern then gets one class:

| Class | Rule | Next step |
|---|---|---|
| **Waste · no sales** | Zero orders, and enough clicks that zero is very unlikely to be bad luck | Negate it in the campaigns where it never sold |
| **Waste · over break-even** | It sells, but ACoS is above the brand's break-even | Negate where it never sold, lower bids where it sells |
| **Winner** | ACoS at or under target with enough orders | Harvest its best search term as an exact keyword |
| **Mixed** | Between target and break-even, or too few orders to judge | Watch |
| **Needs data** | Fewer than 10 clicks, or zero orders that are not conclusive yet | Wait for more clicks |
| **Hold** | The term is a main keyword or one of our own products | Never negated |

**Why it uses a probability, not a fixed click count.** A common rule says "no orders after 20 clicks = negate." That ignores how well the term would normally convert. The triage asks: *if this term converted like its keyword, its campaign or the brand usually does, how likely is zero orders?*

```
chance of 0 orders = (1 − usual conversion rate) ^ clicks
"wrinkle": (1 − 0.072) ^ 85 ≈ 0.2%   → almost certainly waste, not bad luck
```

When that chance is small, the term is marked "unlikely to be chance" and flagged. Otherwise it waits for more clicks. (The demo flags anything under 5%.)

**Every flag was checked before anything was negated.** I sent the flagged terms and their campaigns to the PPC team, and they checked each one in Amazon Ads. Here, "creative co-op" (flagged in the ERP at 0 orders in 171 clicks) showed $458.72 of spend for $375.47 in sales in the Rectangle Tablecloth campaign: a 0.82 ROAS, losing money either way.

![Validating flagged terms with the PPC team](amazon-ppc-ngram-triage/docs/images/validation-chat.png)
<sub>Our team chat. Names, faces, brand names and campaign IDs blurred.</sub>

## Result

- On one 30-day window, the screen sorted **1,780 word patterns**. **221 were waste**, covering $8,870 of spend across 2,491 search terms. **144 were winners**, covering $116,857 in sales.
- I flagged search terms that were **wasting about $100–200 a day**. After reviewing them with the Senior PPC Manager, **we added the first 15+ as negative keywords** in Amazon Ads.

**In progress:** making the screen act directly from the ERP by adding negatives and changing bids through the Amazon Ads API, with a manager's sign-off before anything touches live spend.

---

## Try the demo

**This demo is a simulation.** The company's code and data stay private, so this is a **clean-room rebuild of the same logic on a fake report** for two fictional brands. Words like "disposable", "wrinkle" and a competitor's name are planted as waste for the triage to find. None of the numbers in the demo come from the company.

![Demo app](amazon-ppc-ngram-triage/docs/images/demo.png)

The demo code is in the [`amazon-ppc-ngram-triage/`](amazon-ppc-ngram-triage) folder.

```bash
git clone https://github.com/vishesh-techy/amazon-ppc-ngram-triage.git
cd amazon-ppc-ngram-triage/amazon-ppc-ngram-triage
pip install -r requirements.txt

streamlit run app.py                                 # interactive demo
python -m triage data/sample_search_terms.csv        # command line, 1-word patterns
python -m triage data/sample_search_terms.csv --n 2  # 2-word patterns (catches "cedar lane")
pytest                                               # tests
```

You can also upload your own search-term report (CSV with `brand, campaign, search_term, clicks, spend, orders, sales`) in the app.

```
triage/engine.py          the triage: n-grams, classes, reasons, next steps
data/generate_sample.py   builds the fake search-term report
app.py                    Streamlit demo
tests/                    tests, including the 0.2% example above
```

**Built with:** Python · pandas · Streamlit · pytest

## What I learned

- **Domain first, code second.** The rules only worked because I had run campaigns myself and knew why a manager would keep a high-ACoS term during a launch.
- **A dashboard nobody opens saves nothing.** The UAT sessions mattered as much as the logic.
- **Show the reason, not just the verdict.** "0 orders in 85 clicks: only a 0.2% chance" convinced the team faster than a red label.

---

Vishesh Gyanchandani · [LinkedIn](https://www.linkedin.com/in/vishesh-gyanchandanii) · vigyan86@gmail.com
