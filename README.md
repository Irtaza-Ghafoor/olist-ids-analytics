# Olist End-to-End Analytics: Late deliveries are costing Olist its reviews

**Irtaza Ahmed - Roll No. 03-168252-007**
Introduction to Data Science, Assignment 3+4. Core track plus **Track 4: Data Science (math and stats)**.

> **Answer first:** 6.7% of Olist orders arrive late. A late order causes about **-2.0 stars** and is **+53 pp more likely to get a 1-2 star review**. This comes from propensity-score matching with 6,336 pairs, and AIPW agrees.
>
> The result is robust to hidden confounding: the **E-value is 13.0**, versus 1.96 for the strongest measured confounder.
>
> Cutting late deliveries by 40% avoids about **2,024 late orders and 1,077 bad reviews per year** (95% CI 1,051-1,105). The main levers are a seller SLA for the 68 worst sellers, distance-aware promise dates, and same-state seller matching.

## Repository map
| Path | What it is |
|---|---|
| `data/bronze` / `silver` / `gold` | Medallion layers. Bronze holds the raw CSVs, Silver the cleaned parquet, Gold the star schema. |
| `notebooks/01_bronze_to_silver.ipynb` | Profiling, data-quality findings, cleaning, and 22 Great Expectations checks |
| `notebooks/02_silver_to_gold_star_schema.ipynb` | Star schema (2 facts, 4 dims, int surrogate keys) and integrity checks |
| `notebooks/03_core_analysis_delivery_vs_reviews.ipynb` | EDA and core tests (Mann-Whitney, Cohen's d, Cramér's V, OLS-HC3, logit) |
| `notebooks/04_track4_data_science_stats.ipynb` | Holm-corrected hypotheses with effect sizes, Bayesian A/B, Kaplan-Meier/Cox survival, PSM + AIPW causal inference, E-value sensitivity, what-if impact with CIs |
| `PowerBI/Olist Analytics.pbip` | **Optimized** semantic model and 3-page report (Executive Summary, Drill-down, Diagnostics). Includes RLS by region. |
| `PowerBI_before/Olist Before.pbip` | Naive first-draft model, kept as the "before" in the optimization comparison |
| `fabric/nb_bronze_to_delta.py` | The Fabric notebook run by the Data pipeline `pl_ingest_bronze`. It loads the 9 Bronze CSVs into Delta tables `bronze_*`. |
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

## Optimization evidence (measured on my own model, with the tools the brief names)
| Metric | Before (naive draft) | After (star schema) | Tool |
|---|---|---|---|
| VertiPaq model size | 207.2 MB | **24.6 MB (-88%)** | DAX Studio VertiPaq Analyzer (+ DMV script) |
| Seller league DAX query (cold cache) | 538 ms | 39 ms | `pipeline/measure_model.ps1`, Performance Analyzer |
| Category late/bad-review query | error (M:M breaks RELATED) | 31 ms | same |
| Official Best Practice Analyzer violations | **154 (21 rules)** | **0** | Tabular Editor 2 CLI + Microsoft `BPARules.json` |

Two optimization iterations were driven by the VertiPaq findings:
1. **v1 (28.8 MB):** integer keys, no free text or geolocation, single-direction 1:*, decimal instead of float, labels pushed to Gold.
2. **v2 (24.6 MB):** the `customer_unique_id` GUID text was ~15% of the model, so it was replaced by an int key.

Evidence:
- DAX Studio screenshots: `reports/figures/daxstudio_vertipaq_*.png`.
- BPA results: `reports/bpa_official_before.txt` / `_after.txt`. The fixes are in `pipeline/bpa_fixes.py`, and every ignored rule is justified there.
- Summary: `reports/optimization_summary.json` and `reports/figures/10_optimization_before_after.png`.

The full requirement-to-evidence map is in **`docs/Brief_compliance_checklist.md`**.

## Row-level security
- Five static roles, one per customer region: North, Northeast, Center-West, Southeast, South.
- One dynamic role (`Regional Manager (dynamic)`) that filters `dim_customer[customer_region]` through `security_user_region` with `USERPRINCIPALNAME()`.
- Test it with Modeling -> View as.
