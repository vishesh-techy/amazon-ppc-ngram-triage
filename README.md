# Amazon PPC n-gram triage

Ad spend was leaking through single words, spread over thousands of search terms where nobody would spot it. This is how I found them and turned each one into a clear next step.

It's from my work as an IT Trainee at a home-textile company that sells on Amazon. I've left the company and brand names out on purpose.

> **What's from work and what's simulated**
> - **From work:** the triage I designed inside the company's internal ERP, and the results below. Names and sensitive details in the screenshots are blurred.
> - **Simulated:** the code and data in this repo. The real code and data belong to the company so they stay there. I rebuilt the same logic from scratch on a fake report for two made-up brands, so you can still see how it works.

![The n-gram triage screen in the company's internal ERP](amazon-ppc-ngram-triage/docs/images/ngram-triage.svg)
<sub>The triage screen in our internal ERP. Names and sensitive details blurred.</sub>

**[Try the live demo](https://vishesh-techy.github.io/amazon-ppc-ngram-triage/)** (fake data, nothing to install)

---

## The problem

The company runs Amazon Sponsored Products ads for two brands: **600+ campaigns and 19,000+ customer search terms.**

Nobody is going to read 19,000 rows by hand. And the waste is almost never in one row anyway, it hides in a **word that keeps repeating across search terms and campaigns**:

- "wrinkle" appeared in 67 search terms across 9 campaigns. 85 clicks, about $100 spent, nothing sold.
- People also typed another brand's name. In one campaign that term made back only **82 cents for every dollar spent** (ROAS 0.82).

Each row looks small. Added up, not so small.

![A single search term spending more than it earns, in Amazon Ads](amazon-ppc-ngram-triage/docs/images/amazon-ads-search-term.png)
<sub>Amazon Ads console. Campaign name blurred.</sub>

## What I did

1. **Learned how the PPC team actually decides.** Before writing a single requirement I spent over a month inside live campaigns, launching them, adding keywords, setting exact and phrase negatives.
2. **Designed the triage.** The classes, the rules behind them and what to do next for each one (all below).
3. **Ran user acceptance testing with the Senior PPC Manager.** I sat next to him while he used the first version and wrote down every spot where he got stuck. Then I kept changing the screen until the team was using it instead of their spreadsheets.

## How the triage works

Every search term is split into word patterns (n-grams). A search term counts once for every pattern in it, and a pattern needs at least two search terms to show up. Then each pattern gets one class:

| Class | Rule | Next step |
|---|---|---|
| **Waste · no sales** | Zero orders, and enough clicks that zero is very unlikely to be bad luck | Negate it in the campaigns where it never sold |
| **Waste · over break-even** | It sells, but ACoS is above the brand's break-even | Negate where it never sold, lower bids where it sells |
| **Winner** | ACoS at or under target with enough orders | Harvest its best search term as an exact keyword |
| **Mixed** | Between target and break-even, or too few orders to judge | Watch |
| **Needs data** | Fewer than 10 clicks, or zero orders that are not conclusive yet | Wait for more clicks |
| **Hold** | The term is a main keyword or one of our own products | Never negated |

**Why it uses a probability, not a fixed click count.** The usual rule is "no orders after 20 clicks = negate." Simple, but it ignores how well that term should convert in the first place. So the triage asks: *if this term converted like its keyword, its campaign or the brand usually does, how likely is zero orders?*

```
chance of 0 orders = (1 − usual conversion rate) ^ clicks
"wrinkle": (1 − 0.072) ^ 85 ≈ 0.2%   → almost certainly waste, not bad luck
```

If that chance is tiny, the term gets marked "unlikely to be chance" and flagged. If not, it waits for more clicks. (The demo flags anything under 5%.)

**Nothing got negated without a check.** I sent the flagged terms and their campaigns to the PPC team and they looked each one up in Amazon Ads. The competitor's name is a good example. In the campaign the ERP flagged, it had 0 orders in 171 clicks. In another campaign it did sell, but at a 0.82 ROAS. So it was losing money in both, just in different ways.

![Validating flagged terms with the PPC team](amazon-ppc-ngram-triage/docs/images/validation-chat.png)
<sub>Our team chat. Names, faces, brand names and campaign IDs blurred.</sub>

## Result

- Over one 30-day window the screen sorted **1,780 word patterns**. **221 were waste**, spread over 2,491 search terms. **144 were winners** worth pushing harder.
- The terms I flagged were **wasting about $100–200 a day**. The Senior PPC Manager and I went through them, and **we added the first 15+ as negative keywords** in Amazon Ads.

**In progress:** letting the screen add negatives and change bids straight from the ERP through the Amazon Ads API. A manager still has to sign off before anything touches live spend.

---

## Try the demo

**This demo is a simulation**, the same logic rebuilt on a fake report for two made-up brands. I planted words like "disposable", "wrinkle" and a competitor's name as waste for the triage to find. None of the demo's numbers come from the company.

![Demo app](amazon-ppc-ngram-triage/docs/images/demo.png)

**[Open it in your browser](https://vishesh-techy.github.io/amazon-ppc-ngram-triage/)**, or run the Python version yourself. The Python code is in the [`amazon-ppc-ngram-triage/`](amazon-ppc-ngram-triage) folder.

The browser version (in `docs/`) is the same rules rewritten in JavaScript, with some AI help. A test runs both on the sample report and fails if a single pattern comes out different.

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
tests/                    tests, including the 0.2% example above and the browser check
```

**Built with:** Python · pandas · Streamlit · pytest

## What I learned

- The rules only worked because I'd run campaigns myself first, otherwise I'd have no idea why a manager keeps a high-ACoS term during a launch.
- The UAT sessions mattered as much as the logic. If the team had stayed on their spreadsheets this whole thing would've saved nothing.
- People want the reason, not a verdict. "0 orders in 85 clicks: only a 0.2% chance" convinced the team faster than a red label did.

---

Vishesh Gyanchandani · [LinkedIn](https://www.linkedin.com/in/vishesh-gyanchandanii) · vigyan86@gmail.com
