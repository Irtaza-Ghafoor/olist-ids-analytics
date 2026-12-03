# AI-use log - Irtaza Ahmed (03-168252-007)

Tool used: Claude (Anthropic) through the Claude desktop app, working inside this project folder.

**Policy I followed**
- AI could write code and draft text.
- Every number in the memo, appendix and deck comes from my own executed notebooks or from my own Power BI model.
- I checked each one against those sources before using it.

| # | Stage | What I asked AI for | What I checked / changed myself |
|---|---|---|---|
| 1 | Planning | Read the brief and propose a track and storyline | Chose Track 4. Picked the "late delivery -> reviews" question because it links to every core stage. |
| 2 | Silver | Profiling and cleaning code, Great Expectations suite | Reviewed every DQ finding (814 duplicate review IDs, 'lenght' typos, geolocation outside Brazil). Confirmed all 22 checks pass. |
| 3 | Gold | Star-schema build with surrogate keys | Checked row counts (99,441 orders, 112,650 items) and referential integrity. |
| 4 | Core stats | Test selection and code | Effect sizes matter more than p-values at n ~ 96k. Added Holm correction. |
| 5 | Track 4 | Bayesian A/B, survival, PSM, AIPW code | **Caught a bug:** AIPW with plain OLS gave unstable estimates. Switched to Ridge. Checked that AIPW (-2.00) matches PSM (-2.01). |
| 6 | Track 4 | A formula error (patsy could not parse `distance_km/1000`) | Fixed it with a pre-computed `dist_1000km` column. |
| 7 | Impact | What-if model | Changed the annual run-rate to the last 12 full months (76,124 orders), not calendar 2017. Reported the small revenue effect honestly instead of inflating it. |
| 8 | Power BI | PBIP / TMSL generation, DAX measures, RLS, theme | Opened and refreshed it in Power BI Desktop. Checked the KPIs against the notebooks (GMV R$13.59M, on-time 93.2%, review 4.09). |
| 9 | Optimization | Scripts to measure VertiPaq size, query time and BPA rules | Ran them on **my own** two models. Found that the draft model showed a wrong late rate (8.1% vs 6.8%). |
| 10 | Documents | Drafting memo, appendix and deck text | Re-derived the Beta-Binomial posterior by hand. Checked every figure against the JSON results. |

| 11 | Fabric + GitHub | AI drove the browser to create the private GitHub repo, the Fabric workspace and the Lakehouse | I signed in myself and uploaded the Bronze folder myself. I checked the 9 files and the Delta table in the Lakehouse. |

**Where AI was wrong or needed correcting:**
- An AIPW instability.
- A formula parsing error.
- File-encoding corruption (mojibake) from a PowerShell edit.
- A naive measure counting undelivered orders as late.

All of these were found by checking outputs, not by trusting them.
