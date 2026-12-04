# Olist End-to-End Analytics Project: Submission

**Student:** Irtaza Ahmed
**Roll No:** 03-168252-007
**Course:** Introduction to Data Science, Assignment 3+4 (Combined Computing Problem)
**Track:** Core track + **Track 4: Data Science (math and stats)**

**Business question:** does late delivery *cause* worse reviews at Olist, and what is fixing it worth?

## Answer in one paragraph

6.8% of delivered orders arrive late. Propensity-score matching (6,336 pairs) shows that a late order causes about **-2.0 stars** and **+53 pp** more 1-2 star reviews. A doubly-robust AIPW estimate agrees (-2.00). The result is robust to hidden confounding: the E-value is 13.0, versus 1.96 for the strongest measured confounder. Cutting late deliveries by 40% avoids about **1,077 bad reviews a year** (95% CI 1,051-1,105). The recommendation is a seller SLA for the 68 worst sellers, distance-aware promise dates, and same-state seller matching, piloted in the Northeast.

## Links

| What | Link |
|---|---|
| GitHub repository | https://github.com/Irtaza-Ghafoor/olist-ids-analytics |
| Microsoft Fabric workspace | https://app.fabric.microsoft.com/groups/ca5894ce-0a88-4245-8d78-c94126be9571 |
| Dataset (Kaggle) | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce |

The Fabric workspace is `Olist-IDS-IrtazaAhmed` (Fabric capacity). It contains:
- Lakehouse `olist_lakehouse`, with the 9 raw CSVs in `Files/bronze` and 9 Delta tables `bronze_*`.
- Notebook `nb_bronze_to_delta`.
- Data pipeline `pl_ingest_bronze`, which ran successfully.

Screenshots of all of these are in `4_Project/reports/figures/fabric_*.jpg`, in case the workspace cannot be opened.

## What is in this zip (mapped to the brief's deliverables)

| Brief deliverable | File(s) |
|---|---|
| 1. Fabric workspace (or exported project) and GitHub repo | The links above.<br>Fabric notebook source: `4_Project/fabric/nb_bronze_to_delta.py`<br>Evidence: `4_Project/docs/Fabric_setup.md` |
| 2. Power BI PBIP with the semantic model | `4_Project/PowerBI/Olist Analytics.pbip` (optimized model + 3-page report, RLS)<br>`4_Project/PowerBI_before/Olist Before.pbip` (naive "before" model) |
| 3. Python notebooks (reproducible, requirements.txt) | `4_Project/notebooks/01-04_*.ipynb` (executed, with outputs)<br>`4_Project/requirements.txt`<br>`4_Project/run_pipeline.py` |
| 4. 1-page decision memo + 2-page technical appendix | `1_Decision_Memo_Irtaza_Ahmed.pdf`, `2_Technical_Appendix_Irtaza_Ahmed.pdf` |
| 5. 12-14 slide executive deck | `3_Executive_Deck_Irtaza_Ahmed.pptx` (with ~12-minute speaker notes) and `.pdf` |
| Optimization evidence (DAX Studio, Tabular Editor BPA, VertiPaq, Performance Analyzer) | `4_Project/reports/figures/daxstudio_*.png`, `pbi_performance_analyzer_after.png`<br>`4_Project/reports/bpa_official_before.txt` / `_after.txt`<br>`10_optimization_before_after.png` |
| Process evidence and AI log | `5_AI_use_log.md`<br>`4_Project/docs/Brief_compliance_checklist.md` (every requirement mapped to its evidence) |

## Key results

| Area | Result |
|---|---|
| Data quality | 22 Great Expectations checks, all pass. Fixed 814 duplicate review IDs, column typos, and geolocation points outside Brazil |
| Star schema | 2 facts (orders 99,441, items 112,650) + 4 dims, integer surrogate keys |
| Semantic model | 44 DAX measures, single-direction 1:* relationships, RLS with 5 region roles + 1 dynamic `USERPRINCIPALNAME()` role |
| Optimization: VertiPaq size (DAX Studio) | 207.2 MB -> **24.6 MB (-88%)** |
| Optimization: official BPA (Tabular Editor 2) | **154 violations (21 rules) -> 0** |
| Optimization: seller query (cold cache) | 538 ms -> 39 ms |
| Track 4 | Holm-corrected tests with effect sizes, Bayesian A/B, Kaplan-Meier + Cox survival, PSM + AIPW, E-value. Beta-Binomial posterior derived by hand (appendix A5) |

## How to open and run

**Power BI**
1. Open `4_Project/PowerBI/Olist Analytics.pbip` in Power BI Desktop.
2. Go to **Transform data -> Manage parameters -> ProjectFolder**. Set it to the full path of the `4_Project` folder on your computer, using forward slashes, e.g. `C:/Users/you/Downloads/4_Project`.
3. Press **Refresh**.

The model reads the Gold parquet files in `4_Project/data/gold`.

**Python (full rebuild)**
1. Run `pip install -r requirements.txt`.
2. Put the Kaggle `archive.zip` in `4_Project/`. It is not included, to keep this zip small.
3. Run `python run_pipeline.py`. This goes Bronze -> Silver -> Gold -> notebooks -> Power BI project -> documents.

For the late data drop, run `python run_pipeline.py --drop <folder>`. It appends the new CSVs, de-duplicates them, checks for schema drift, and rebuilds everything.
