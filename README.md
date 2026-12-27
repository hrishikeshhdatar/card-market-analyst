# Card market analyst

**Live page:** https://card-market-analyst.vercel.app

What did RBI's card ban really cost Kotak, and can the same method watch every bank every month?

**Finding.** Kotak ended the 2024-25 ban up to 17 lakh credit cards (25%) below its estimated path, the most unusual gap of 13 banks. Its spending gap (8%) is not proven. The result leans on leaving out RBL Bank, which ended its card tie-up with Bajaj Finance during the ban; put RBL back and the gap is 21%, second of 16.

**System.** A new RBI file is fetched, checked, scanned for unusual banks, explained, sized and written up for a person to approve: spot it, explain it, measure it.

## Run it
```
python3 -m venv .venv && . .venv/bin/activate      # Mac and Linux
python3 -m pip install -r requirements.txt
sh run.sh                                  # rebuild everything and run the checks
python3 src/update.py                      # look for a new RBI month
python3 src/monthly.py out/cards.duckdb out/month.json 2024-07   # one month
cd site && python3 -m http.server          # open the page
```

## New months
`update.py` reads rbi.org.in directly (no key). If that is blocked it uses Firecrawl when FIRECRAWL_API_KEY is set. A file goes in only if the banks add up to RBI's total, no big bank is missing or brand new, the layout and unit are unchanged and no column has moved. Otherwise it waits in `held/` until a person runs `update.py --accept <id>`. On past data these checks would have stopped 5 of 117 months, all for a real reason. It also re-reads the last two months and records any revision in `log/revisions.csv`.

`.github/workflows/monthly.yml` does this every day on GitHub. It has not been run on GitHub yet.

## Files
| File | Job |
|---|---|
| `raw/` | One RBI page per month, from January 2017 |
| `src/build_db.py` | 3 layouts, 3 units, changing bank names -> one DuckDB table; logs every issue |
| `src/update.py` | Fetch, check and add the next month |
| `src/impact.py`, `src/robust.py` | The Kotak and HDFC Bank studies: synthetic control, placebo banks, fake dates, 9 set-ups |
| `src/engine.py` | The detector. Fixed rules, no bank or month hard-coded, no future data |
| `src/auto_impact.py` | The same study after any alert, with the start month and comparison banks chosen by rule |
| `src/monthly.py`, `src/events.csv` | One month end to end, matched to public events |
| `evidence/cases.json` | Seven alerts searched and read by Claude, with sources |
| `evidence/ai_results.json` | The recorded AI test results |
| `src/evaluate.py` | Documented events, 600 planted errors, alert load |
| `src/calibrate.py`, `src/followup.py` | False "clear" rate, planted losses, and whether alerts still hold after three months |
| `src/scorecard.py`, `log/` | Live scorecard: every new month written down before the answer is known |
| `src/ai_cases.py` | 18 blinded AI test cases in 3 versions |
| `src/verify.py` | Rechecks the claims on the page, many straight from the raw files |
| `site/` | The page: Kotak study, monthly monitor, and how it was tested |
| `memo/` | The two-page memo, also served as `site/memo.pdf` |

## How good is it?
- 8 of 13 documented events caught. Four of the 13 shaped the rules and the full alert list had been seen, so this is a check, not a blind test. The live scorecard is the blind test.
- "New cards stopped" still held three months later in 29 of 35 alerts, against 33% for an ordinary bank-month.
- A single bank's drop used to be labelled "unused cards closed". That was no better than chance, so it is now "cause unclear".
- The impact study says "clear" for 28 of 300 bank-dates with no known event, and calls a planted 20% loss clear only 18 times in 40. "Not proven" does not mean nothing happened.
- Claude named the right cause in 47 of 54 blinded answers, with no false alarm in 15 quiet-month answers. Clean data and checks did not raise its score (16, 15 and 16 of 18). Searching the web, it found the documented reason in 8 of 8 widely reported events and claimed nothing in 8 of 8 months with no alert.
- One-digit typos mostly get through (12 of 100 caught).

## Limits
- An alert picks a bank because it looks odd, so a high rank partly proves itself. Only a public event that fixes the date can turn a result into "likely effect".
- `events.csv` is kept by hand. The page's search needs a person to accept what it finds.
- Each AI test was run once (28 December 2026), so another run could score differently.
- RBI counts cards, not customers.

Data: Reserve Bank of India, bank-wise ATM/POS/card statistics.
