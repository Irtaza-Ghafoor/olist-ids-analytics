# Brief compliance checklist - every requirement mapped to its evidence

Brief: *Olist End-to-End Analytics Project* (Assignment 3+4). Core track + **Track 4: Data Science (math and stats)**.
Irtaza Ahmed, 03-168252-007.

## 1. Core track

| Stage | What the brief asks for | Where the evidence is |
|---|---|---|
| Ingest | Load the 9 Olist CSVs into a Fabric Lakehouse (Bronze) using a Data Factory pipeline or Dataflow Gen2 | Workspace `Olist-IDS-IrtazaAhmed`, Lakehouse `olist_lakehouse` (`docs/Fabric_setup.md`).<br>The 9 CSVs are in `Files/bronze` (`reports/figures/fabric_01_bronze_upload.jpg`, `fabric_02_lakehouse_bronze.jpg`).<br>The Data pipeline `pl_ingest_bronze` runs the notebook `nb_bronze_to_delta` (source: `fabric/nb_bronze_to_delta.py`), which writes 9 Delta tables `bronze_*` (`fabric_04_*.jpg`, `fabric_05_*.jpg`). |
| Clean | Python notebook for cleaning and quality checks (Silver) | `notebooks/01_bronze_to_silver.ipynb`. It contains the profiling and DQ findings, plus 22 Great Expectations checks, all passing (`reports/dq_results*`). |
| Model | Star schema: fact orders/items; dims customer, seller, product, date (Gold) | `notebooks/02_silver_to_gold_star_schema.ipynb`: 2 facts, 4 dims, int surrogate keys, and FK integrity checks. Diagram: `reports/figures/12_star_schema.png` |
| Semantic layer | Power BI semantic model with relationships, DAX measures and RLS by region | `PowerBI/Olist Analytics.pbip`: 6 single-direction 1:* relationships and 44 measures in display folders. RLS has 5 static region roles plus a dynamic `USERPRINCIPALNAME()` role, tested with View as (`reports/figures/pbi_rls_view_as_northeast.png`). |
| Analysis | EDA and statistical testing on one business question | `notebooks/03_core_analysis_delivery_vs_reviews.ipynb`. Question: delivery delays vs review scores. Methods: Mann-Whitney, Cohen's d, Cramér's V, OLS-HC3, logit. |
| Report | 3-page Power BI report: executive summary, drill-down, diagnostics | Report pages and screenshots `reports/figures/pbi_page1.png`, `pbi_page2.png`, `pbi_page3.png` |
| Optimization | Profile and improve the model, with before/after evidence, using DAX Studio, Tabular Editor + BPA, VertiPaq Analyzer and Performance Analyzer | See section 2 below |
| Recommendation | 1-page decision memo with quantified business impact | `deliverables/1_Decision_Memo_Irtaza_Ahmed.pdf` (1 page). Impact: avoided late orders and bad reviews, with a 95% CI |

## 2. Optimization evidence ("screenshots of their own model's metrics")

| The brief requires | Before | After | Evidence |
|---|---|---|---|
| Model size (VertiPaq Analyzer in DAX Studio) | 207.18 MB | 24.55 MB (-88%) | `daxstudio_vertipaq_before_summary.png`, `daxstudio_vertipaq_before_tables.png`<br>`daxstudio_vertipaq_v1_*.png` (28.77 MB, first optimized model)<br>`daxstudio_vertipaq_v2_*.png` (24.55 MB) |
| Query time | Seller league 538 ms (cold); category query fails (M:M breaks RELATED) | 39 ms / 31 ms | `reports/perf_before_after.json` (cold-cache DMV timings, `pipeline/measure_model.ps1`)<br>`pbi_performance_analyzer_after.png` (Performance Analyzer, DAX query 2 ms) |
| Which Tabular Editor BPA rules were fixed | 154 violations across 21 official rules | 0 | `reports/bpa_official_before.txt`, `bpa_official_after.txt` (Tabular Editor 2 CLI with Microsoft `BPARules.json`). Fixes are in `pipeline/bpa_fixes.py`; documented exceptions are in `IGNORED` |
| Summary chart | | | `reports/figures/10_optimization_before_after.png`, `reports/optimization_summary.json` |

There were two optimization iterations, driven by VertiPaq findings:

1. **v1 (28.77 MB):**
   - Integer surrogate keys.
   - Dropped free text and the 1M-row geolocation table.
   - Single-direction relationships, no M:M.
   - Decimal instead of float.
   - Labels moved upstream to Gold.
2. **v2 (24.55 MB):** VertiPaq showed that the `customer_unique_id` GUID text was about 15% of the model, so it was replaced by an int `customer_unique_key`.

## 3. Track 4 - Data Science (math and stats)

| Requirement | Evidence (`notebooks/04_track4_data_science_stats.ipynb`) |
|---|---|
| Hypothesis testing with effect sizes | 5 hypotheses, Holm-corrected, each with an effect size and a magnitude label |
| Bayesian A/B reanalysis | Beta-Binomial, same-state vs cross-state bad-review rate. Reports P(B worse), lift and its 95% credible interval |
| Survival analysis on delivery time | Kaplan-Meier by region with a log-rank test. Cox PH (C-index, hazard ratios), with undelivered orders right-censored |
| Causal inference | PSM (1:1, caliper; balance plot) and doubly-robust AIPW.<br>**E-value sensitivity analysis** (section 4b): a hidden confounder would need RR ≈ 13 with both lateness and bad reviews, versus 1.96 for the strongest measured confounder. |
| Derive one estimator by hand | Technical appendix A5: Beta-Binomial posterior mean (conjugacy), checked against the data |

## 4. Deliverables

| # | Deliverable | Evidence |
|---|---|---|
| 1 | Fabric workspace (or exported project) and a GitHub repo | Fabric workspace `Olist-IDS-IrtazaAhmed`. GitHub (private): `Irtaza-Ghafoor/olist-ids-analytics` |
| 2 | Power BI .pbix/PBIP with the semantic model | `PowerBI/Olist Analytics.pbip` (optimized), `PowerBI_before/Olist Before.pbip` (naive draft) |
| 3 | Python notebooks, reproducible, with requirements.txt | `notebooks/01-04`, `requirements.txt`, `run_pipeline.py` (one command; `--drop` handles the late data drop) |
| 4 | 1-page decision memo and 2-page technical appendix | `deliverables/1_Decision_Memo_*.pdf` (1 page), `2_Technical_Appendix_*.pdf` (2 pages) |
| 5 | 12-14 slide executive deck, about 12 minutes | `deliverables/3_Executive_Deck_*.pptx/.pdf`. 13 slides following the suggested flow (slides 1-13); AI-use and reproducibility notes are in `AI_use_log.md` and `README.md` |

## 5. "Design relies on..." items

| Item | Evidence |
|---|---|
| Personalized scope | Business question, storyline and recommendations are my own (seller SLA, distance-aware promises, Northeast pilot) |
| Late data drop | `python run_pipeline.py --drop <folder>` appends new CSVs to Bronze, de-duplicates, checks schema drift, then rebuilds Silver, Gold, notebooks, Power BI and documents |
| Process evidence | Git history, executed notebooks with outputs, `reports/` JSON results, the screenshots above, and `docs/Fabric_setup.md` |
| Tool-generated optimization metrics | DAX Studio, Tabular Editor 2 BPA, Performance Analyzer screenshots and outputs (section 2) |
| Live viva | `deliverables/4_Viva_Notes_Urdu.md` (likely questions and answers) |
| AI log | `AI_use_log.md`: what was asked, what I checked, and where the AI was wrong |
