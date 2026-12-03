# Olist End-to-End Analytics: Late deliveries are costing Olist its reviews

**Irtaza Ahmed - Roll No. 03-168252-007**
Introduction to Data Science, Assignment 3+4. Core track plus **Track 4: Data Science (math and stats)**.

> **Answer first:** 6.7% of Olist orders arrive late. A late order causes about **-2.0 stars** and is **+53 pp more likely to get a 1-2 star review**. This comes from propensity-score matching with 6,336 pairs, and AIPW agrees.
>
> Cutting late deliveries by 40% avoids about **2,024 late orders and 1,077 bad reviews per year**. The main levers are a seller SLA for the 68 worst sellers, distance-aware promise dates, and same-state seller matching.

## Repository map
| Path | What it is |
|---|---|
| `data/bronze` / `silver` / `gold` | Medallion layers. Bronze holds the raw CSVs, Silver the cleaned parquet, Gold the star schema. |
| `notebooks/01_bronze_to_silver.ipynb` | Profiling, data-quality findings, cleaning, and 22 Great Expectations checks |
| `notebooks/02_silver_to_gold_star_schema.ipynb` | Star schema (2 facts, 4 dims, int surrogate keys) and integrity checks |
| `notebooks/03_core_analysis_delivery_vs_reviews.ipynb` | EDA and core tests (Mann-Whitney, Cohen's d, Cramér's V, OLS-HC3, logit) |
| `notebooks/04_track4_data_science_stats.ipynb` | Holm-corrected hypotheses with effect sizes, Bayesian A/B, Kaplan-Meier/Cox survival, PSM + AIPW causal inference, what-if impact |
| `PowerBI/Olist Analytics.pbip` | **Optimized** semantic model and 3-page report (Executive Summary, Drill-down, Diagnostics). Includes RLS by region. |
| `PowerBI_before/Olist Before.pbip` | Naive first-draft model, kept as the "before" in the optimization comparison |
| `pipeline/` | Scripts that generate and execute the notebooks, the Power BI project, the measurement scripts and the documents |
| `reports/` | Figures, JSON results, DQ results, BPA results, before/after performance |
| `deliverables/` | 1-page decision memo, 2-page technical appendix, 14-slide executive deck (docx/pptx and PDF) |
| `AI_use_log.md` | How AI was used, and how its output was checked |
| `docs/Fabric_setup.md` | Fabric evidence and steps. Workspace `Olist-IDS-IrtazaAhmed` (Fabric capacity). Lakehouse `olist_lakehouse` with 9 Bronze CSVs in `Files/bronze`. Delta table `olist_orders_dataset`. |

## Reproduce
```bash
pip install -r requirements.txt
python run_pipeline.py                  # Bronze -> Silver -> Gold -> notebooks -> Power BI project -> documents
python run_pipeline.py --drop new_csvs  # late data drop: append and de-duplicate new CSVs in Bronze (schema-drift check), then rebuild
```
After that, open `PowerBI/Olist Analytics.pbip` in Power BI Desktop and press **Refresh**.

## Optimization evidence (measured on my own model)
| Metric | Before | After |
|---|---|---|
| VertiPaq model size | 207 MB | 43 MB (-79%) |
| Seller league DAX query (cold cache) | 538 ms | 23 ms |
| Category late/bad-review query | error (M:M breaks RELATED) | 23 ms |
| Best-practice rule violations | 65 (13 rules) | 0 |

Measurement scripts:
- `pipeline/measure_model.ps1`: DMV/VertiPaq size and cold-cache timings via ADOMD.
- `pipeline/bpa_compare.py`: Tabular Editor BPA rule set.

Results are in `reports/perf_before_after.json` and `reports/bpa_results.csv`. The chart is `reports/figures/10_optimization_before_after.png`.

## Row-level security
- Five static roles, one per customer region: North, Northeast, Center-West, Southeast, South.
- One dynamic role (`Regional Manager (dynamic)`) that filters `dim_customer[customer_region]` through `security_user_region` with `USERPRINCIPALNAME()`.
- Test it with Modeling -> View as.
