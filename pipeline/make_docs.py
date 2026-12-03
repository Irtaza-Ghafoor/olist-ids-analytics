"""Generate the decision memo, technical appendix (docx) and 14-slide executive deck (pptx) from saved results."""
import json, os
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from pptx import Presentation
from pptx.util import Inches as PI, Pt as PP
from pptx.dml.color import RGBColor as PC
from pptx.enum.shapes import MSO_SHAPE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG, OUT = f"{ROOT}/reports/figures", f"{ROOT}/deliverables"
os.makedirs(OUT, exist_ok=True)
C = json.load(open(f"{ROOT}/reports/core_results.json"))
T = json.load(open(f"{ROOT}/reports/track4_results.json"))
O = json.load(open(f"{ROOT}/reports/optimization_summary.json"))
S, K, B = T["survival"], T["causal"], T["bayes"]
imp = {round(r["reduction"], 2): r for r in T["impact"]}[0.4]
NAME, ROLL = "Irtaza Ahmed", "03-168252-007"
NAVY, TEAL, CORAL = (0x14, 0x21, 0x3D), (0x0F, 0x9D, 0x8A), (0xE4, 0x57, 0x2E)
pct = lambda x, d=1: f"{x*100:.{d}f}%"

# ------------------------------------------------------------------ DOCX helpers
def doc_base(title, sub):
    d = Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = Cm(1.5); s.left_margin = s.right_margin = Cm(1.8)
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10)
    p = d.add_paragraph(); r = p.add_run(title); r.bold = True; r.font.size = Pt(16); r.font.color.rgb = RGBColor(*NAVY)
    p = d.add_paragraph(); r = p.add_run(sub); r.font.size = Pt(9); r.font.color.rgb = RGBColor(0x6B, 0x7A, 0x90)
    return d

def h(d, t):
    p = d.add_paragraph(); p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
    r = p.add_run(t); r.bold = True; r.font.size = Pt(11.5); r.font.color.rgb = RGBColor(*TEAL)

def para(d, t, bold_lead=None, size=10):
    p = d.add_paragraph(); p.paragraph_format.space_after = Pt(3)
    if bold_lead: r = p.add_run(bold_lead); r.bold = True; r.font.size = Pt(size)
    r = p.add_run(t); r.font.size = Pt(size); return p

def bullet(d, t, lead=None):
    p = d.add_paragraph(style="List Bullet"); p.paragraph_format.space_after = Pt(1)
    if lead: r = p.add_run(lead); r.bold = True
    p.add_run(t)

def table(d, rows, widths=None):
    t = d.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Light Grid Accent 1"
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            for p in c.paragraphs:
                for r in p.runs: r.font.size = Pt(8.5); r.bold = (i == 0)
    return t

sub = f"{NAME}  |  Roll No. {ROLL}  |  Introduction to Data Science - Assignment 3+4 (Track 4: Data Science)  |  Olist Brazilian E-commerce, 99,441 orders, Sep 2016 - Oct 2018"

# ------------------------------------------------------------------ 1-page decision memo
d = doc_base("Decision Memo: Late deliveries are costing Olist its reviews - fix the tail, not the average", sub)
para(d, "To: Head of Operations, Olist   |   From: " + NAME + "   |   Decision requested: approve a 40% late-delivery reduction programme focused on high-risk sellers and long-distance routes.", size=9)
h(d, "The problem")
para(d, f"{pct(C['late_rate'])} of delivered orders arrive after the promised date. These orders score {C['review_late']:.2f} stars vs "
        f"{C['review_ontime']:.2f} on time, and {pct(C['bad_late'],0)} of them get a 1-2 star review (vs {pct(C['bad_ontime'],0)} on time). "
        "Olist already promises ~24 days but delivers in ~12, so the problem is the late tail, not average speed.")
h(d, "What the evidence says")
bullet(d, f" Propensity-score matching on 6,336 late/on-time pairs (max SMD {K['max_smd_after']:.3f}) shows lateness itself causes "
          f"{K['att_review']:.2f} stars (95% CI {K['att_review_ci'][0]:.2f} to {K['att_review_ci'][1]:.2f}) and +{K['att_bad']*100:.0f} pp bad-review risk; "
          f"a doubly-robust AIPW estimate agrees ({K['aipw_review']:.2f}). E-value {K['evalue_bad']:.1f}: a hidden confounder would need to be ~{K['evalue_bad']/K['rr_region_bench']:.0f}x stronger than region to explain it away.", "Causal, not just correlation:")
bullet(d, f" Same-state orders get bad reviews {pct(B['rate_A'])} of the time vs {pct(B['rate_B'])} cross-state; "
          f"P(cross-state worse) = {B['p_B_worse']:.2f}, lift {pct(B['lift_mean'],0)} (95% CrI {pct(B['lift_lo'],0)}-{pct(B['lift_hi'],0)}).", "Bayesian A/B:")
bullet(d, f" Median delivery is {S['median_by_region']['Southeast']:.1f} days in the Southeast but {S['median_by_region']['North']:.1f} in the North "
          f"(log-rank chi2 = {S['logrank_chi2']:,.0f}); same-state shipping is delivered {S['hr']['same_state']:.2f}x faster (Cox HR).", "Where it hurts:")
bullet(d, f" The worst {C['worst_sellers']} sellers create {pct(C['worst_sellers_share'],0)} of all late items.", "Who causes it:")
h(d, "Recommendation and quantified impact (12-month run-rate of 76,124 orders)")
table(d, [["Lever", "Action", "Owner"],
          ["1. Seller SLA", f"Put the worst {C['worst_sellers']} sellers on a late-rate SLA with dispatch alerts / delisting after 2 strikes", "Seller ops"],
          ["2. Smarter promise", "Add distance + region to the promised date for North/Northeast and cross-state routes", "Data science"],
          ["3. Local fulfilment", "Push same-state seller matching in search ranking for North/Northeast buyers", "Marketplace"],
          ["4. Monitor", "Power BI dashboard (Late Rate %, Bad Review %, What-if) reviewed weekly; RLS by region manager", "BI"]])
para(d, "")
para(d, f"A 40% cut in late orders avoids ~{imp['avoided_late_orders']:,.0f} late orders and ~{imp['avoided_bad_reviews']:,.0f} bad reviews per year (95% CI {imp['avoided_bad_reviews_lo']:,.0f}-{imp['avoided_bad_reviews_hi']:,.0f}) "
        f"and lifts the average rating by ~{imp['avg_rating_gain']:.2f} stars. ", "Impact: ")
para(d, f"the direct repeat-purchase revenue effect is small (~R${imp['retained_revenue_R']:,.0f}/yr) because only ~3% of Olist customers ever buy twice; "
        "the value is reputational (ratings drive marketplace ranking and conversion), so we recommend measuring the programme on Bad Review % and seller rating, not revenue.", "Honest caveat: ")
para(d, "Pilot the seller SLA (lever 1) in the Northeast for 8 weeks with a matched control region, and read the result on the dashboard's Diagnostics page.", "Next step: ")
d.save(f"{OUT}/1_Decision_Memo_Irtaza_Ahmed.docx")

# ------------------------------------------------------------------ 2-page technical appendix
d = doc_base("Technical Appendix: methods, assumptions and a hand-derived estimator", sub)
h(d, "A1. Pipeline and data quality")
para(d, "Bronze: the 9 raw Olist CSVs landed unchanged in the Fabric Lakehouse; the Data pipeline pl_ingest_bronze runs a notebook that writes them to 9 Delta tables with audit columns. Silver: types fixed, 'lenght' typos corrected, categories translated, reviews de-duplicated to one per order, "
        "geolocation reduced to the median per zip and clipped to Brazil's bounding box, delivery features derived (delivery_days, delay_days, is_late). "
        "22 Great Expectations checks (uniqueness, nulls, ranges, referential integrity) all pass. Gold: star schema with int32 surrogate keys - "
        "fact_orders, fact_order_items, dim_customer, dim_seller, dim_product, dim_date; seller-customer haversine distance on items.")
h(d, "A2. Hypothesis tests (Holm-corrected, alpha = 0.05) with effect sizes")
table(d, [["Hypothesis", "Test", "Effect", "Size"]] + [[x["Hypothesis"], "Mann-Whitney / Kruskal / z / Spearman", f"{x['Effect measure']} = {x['Effect']:.3f}", x["Magnitude"]] for x in T["holm"]])
para(d, "With n ~ 96k nearly everything is 'significant', so effect sizes decide what matters: only H1 (lateness -> reviews) is large. H4-H5 are statistically real but practically negligible.", size=9)
h(d, "A3. Survival analysis")
para(d, f"Time-to-delivery modelled with Kaplan-Meier (median {S['median_days']} days) and a Cox proportional-hazards model (C-index {S['c_index']:.2f}). "
        f"Hazard > 1 means faster delivery: same-state HR {S['hr']['same_state']:.2f}, each extra 1,000 km HR {S['hr']['distance_1000km']:.2f}. "
        "Undelivered orders are right-censored at their last status date, so they inform the curve without biasing it.")
h(d, "A4. Causal inference")
para(d, f"Treatment = late delivery. Propensity e(x) from a logistic model on distance, region, freight, weight, items, price, month and Q4 peak. "
        f"1:1 nearest-neighbour matching without replacement, caliper 0.2 SD of logit(e). All covariates balanced (max |SMD| {K['max_smd_after']:.3f} < 0.1). "
        f"ATT on review {K['att_review']:.2f} (bootstrap CI {K['att_review_ci'][0]:.2f} to {K['att_review_ci'][1]:.2f}); naive difference {K['naive_review']:.2f}, "
        f"so confounding is small. AIPW (doubly robust, Ridge outcome models) gives {K['aipw_review']:.2f} and +{K['aipw_bad']*100:.1f} pp bad reviews. "
        f"Sensitivity (E-value, VanderWeele & Ding 2017): matched risk ratio of a 1-2 star review = {K['rr_bad']:.1f}, E-value {K['evalue_bad']:.1f} "
        f"(CI bound {K['evalue_bad_ci']:.1f}); for stars E-value {K['evalue_review']:.1f}. An unmeasured confounder (e.g. product quality) would need RR > {K['evalue_bad_ci']:.0f} "
        f"with both lateness and bad reviews; the strongest measured confounders reach only {K['rr_region_bench']:.2f} (North/Northeast) and {K['rr_dist_bench']:.2f} (far distance). The conclusion is robust.")
h(d, "A5. Hand derivation: Beta-Binomial posterior for the bad-review rate")
para(d, "Let theta be the probability that an order gets a 1-2 star review. For n orders with k bad reviews the likelihood is Binomial:")
para(d, "    p(k | theta) = C(n,k) theta^k (1 - theta)^(n-k)")
para(d, "Take a Beta(a, b) prior:  p(theta) = theta^(a-1) (1 - theta)^(b-1) / B(a, b).  By Bayes' rule the posterior is proportional to likelihood x prior:")
para(d, "    p(theta | k) ∝ theta^k (1-theta)^(n-k) · theta^(a-1) (1-theta)^(b-1) = theta^(a+k-1) (1-theta)^(b+n-k-1)")
para(d, "This is the kernel of a Beta distribution, so  theta | k ~ Beta(a + k, b + n - k)  (conjugacy). The posterior mean is the estimator:")
para(d, "    E[theta | k] = (a + k) / (a + b + n);   with the uniform prior a = b = 1:   theta_hat = (1 + k) / (2 + n).")
para(d, f"Check on our data (same-state, A): n = {B['nA']:,}, theta_hat = {B['rate_A']:.4f}; cross-state (B): n = {B['nB']:,}, theta_hat = {B['rate_B']:.4f}. "
        "Because n is large the prior adds just 1 success and 1 failure, so the estimate equals the sample proportion to 4 decimals. "
        "P(theta_B > theta_A) and the lift CI are obtained by Monte Carlo: 200,000 draws from each posterior.")
h(d, "A6. Power BI model optimization")
table(d, [["Metric", "Before (naive draft)", "After (star schema)"],
          ["VertiPaq size (DAX Studio)", f"{O['size_mb']['before']:.1f} MB", f"{O['size_mb']['after']:.1f} MB (-{(1-O['size_mb']['after']/O['size_mb']['before'])*100:.0f}%)"],
          ["Seller league query (cold)", f"{O['query_ms']['before']['Q3 Seller league']:.0f} ms", f"{O['query_ms']['after']['Q3 Seller league']:.0f} ms"],
          ["Category late/bad query", "error (M:M breaks RELATED)", f"{O['query_ms']['after']['Q4 Category late/bad']:.0f} ms"],
          ["Official BPA violations (Tabular Editor 2)", f"{O['bpa_total']['before']} ({O['bpa_rules_failed']['before']} rules)", f"{O['bpa_total']['after']}"],
          ["Bi-directional relationships", str(O['bidirectional']['before']), "0"]])
para(d, "Fixes: integer surrogate keys, dropped free-text and 1M-row geolocation, auto date/time off + dim_date, single-direction 1:* relationships, "
        "DIVIDE, hidden keys, display folders, descriptions, decimal not float, labels pushed upstream to Gold, RLS (5 static region roles + dynamic USERPRINCIPALNAME role). "
        "Tools: Tabular Editor 2 CLI with Microsoft's BPARules.json (justified exceptions annotated on the object), DAX Studio VertiPaq Analyzer, Power BI Performance Analyzer. "
        "VertiPaq showed customer_unique_id (GUID text) was ~15% of the model; replacing it with an integer key took the model from 28.8 to 24.6 MB.", size=9)
d.save(f"{OUT}/2_Technical_Appendix_Irtaza_Ahmed.docx")

# ------------------------------------------------------------------ 14-slide deck
prs = Presentation(); prs.slide_width, prs.slide_height = PI(13.333), PI(7.5)
blank = prs.slide_layouts[6]

def box(s, x, y, w, hh, fill=None):
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, PI(x), PI(y), PI(w), PI(hh)); sh.line.fill.background()
    if fill: sh.fill.solid(); sh.fill.fore_color.rgb = PC(*fill)
    else: sh.fill.background()
    return sh

def text(s, x, y, w, hh, lines, size=16, color=(0x22, 0x22, 0x22), bold=False):
    tb = s.shapes.add_textbox(PI(x), PI(y), PI(w), PI(hh)); tf = tb.text_frame; tf.word_wrap = True
    for i, l in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.space_after = PP(8)
        r = p.add_run(); r.text = l; r.font.size = PP(size); r.font.color.rgb = PC(*color); r.font.bold = bold; r.font.name = "Calibri"
    return tb

def slide(n, title, takeaways, img=None, note=""):
    s = prs.slides.add_slide(blank)
    box(s, 0, 0, 13.333, 1.05, NAVY)
    text(s, 0.4, 0.18, 11.6, 0.8, title, 26, (255, 255, 255), True)
    text(s, 12.2, 0.35, 1, 0.5, f"{n}/14", 12, (0xCC, 0xD5, 0xE0))
    box(s, 0, 7.2, 13.333, 0.3, (0xF1, 0xF4, 0xF8))
    text(s, 0.4, 7.2, 12, 0.3, f"{NAME} | {ROLL} | Olist end-to-end analytics", 10, (0x6B, 0x7A, 0x90))
    if img:
        s.shapes.add_picture(f"{FIG}/{img}", PI(0.4), PI(1.3), width=PI(8.4))
        box(s, 9.0, 1.3, 0.08, 5.6, TEAL)
        text(s, 9.25, 1.3, 3.8, 5.6, takeaways, 15)
    else:
        text(s, 0.6, 1.5, 12, 5.5, takeaways, 20)
    if note: s.notes_slide.notes_text_frame.text = note
    return s

# 1 title + question
s = prs.slides.add_slide(blank); box(s, 0, 0, 13.333, 7.5, NAVY); box(s, 0.6, 3.75, 2.5, 0.08, TEAL)
text(s, 0.6, 1.3, 12, 1.2, "Late deliveries are costing Olist its reviews", 40, (255, 255, 255), True)
text(s, 0.6, 2.5, 12, 1.2, "Business question: does late delivery CAUSE worse reviews and lost customers - and what is fixing it worth?", 22, (0xCC, 0xD5, 0xE0))
text(s, 0.6, 4.1, 12, 1.5, [f"{NAME}  |  Roll No. {ROLL}", "Introduction to Data Science - Assignment 3+4, Track 4 (Data Science: math and stats)", "December 2026"], 16, (255, 255, 255))
slide(2, "Executive summary: the answer first", [
    f"YES - lateness causes bad reviews. A late order loses {abs(K['att_review']):.1f} stars and is +{K['att_bad']*100:.0f} pp more likely to get 1-2 stars (propensity-matched).",
    f"{pct(C['late_rate'])} of orders are late; the North/Northeast and cross-state routes are worst; {C['worst_sellers']} sellers create {pct(C['worst_sellers_share'],0)} of late items.",
    f"Cutting late orders 40% avoids ~{imp['avoided_late_orders']:,.0f} late orders and ~{imp['avoided_bad_reviews']:,.0f} bad reviews a year (+{imp['avg_rating_gain']:.2f} stars).",
    "Recommendation: seller SLA + distance-aware promise dates + same-state matching, piloted in the Northeast."])
slide(3, "Business context and KPIs", [
    f"Olist: Brazilian marketplace connecting small sellers to buyers. {C['orders']:,} orders, R${C['gmv']/1e6:.1f}M GMV, AOV ~R${T['aov']:.0f}.",
    f"KPIs: On-time {pct(1-C['late_rate'])}, Avg review 4.09, Bad review % 15.5, Repeat customers ~3%.",
    "Late-rate spikes follow peaks (Black Friday 2017, Feb-Mar 2018) while GMV keeps growing."], "01_gmv_and_late_rate.png")
slide(4, "Data landscape and key data-quality findings", [
    "9 CSVs, ~1.55M rows: orders, items, payments, reviews, customers, sellers, products, categories, geolocation.",
    "Found: 814 duplicate review IDs, 551 orders with 2+ reviews, 610 products without category, 'lenght' column typos, "
    "1M geolocation rows (262k duplicates, 42 outside Brazil), 23 orders delivered before shipping, 8 delivered with no date.",
    "Fixed in Silver: one review per order, translated categories, median point per zip, Brazil bounding box.",
    "22 Great Expectations checks - all pass."])
slide(5, "Architecture: Bronze / Silver / Gold", [
    "Bronze: 9 raw CSVs in Fabric Lakehouse olist_lakehouse/Files/bronze; Data pipeline pl_ingest_bronze runs notebook nb_bronze_to_delta -> 9 Delta tables bronze_* with audit columns.",
    "Silver: cleaned, typed, delivery features, GE-validated.",
    "Gold: star schema in parquet / Delta.",
    "Serve: Power BI semantic model; Analyse: notebooks 03-04.",
    "run_pipeline.py re-runs everything when the late data drop arrives."], "11_architecture.png")
slide(6, "Data model and semantic layer", [
    "2 facts + 4 dimensions, integer surrogate keys, 1:* single-direction relationships.",
    "40+ DAX measures in folders: Sales, Delivery, Reviews, Impact (what-if).",
    "Geography hierarchy Region > State > City.",
    "RLS: 5 static region roles + dynamic USERPRINCIPALNAME role."], "12_star_schema.png")
slide(7, "Insight #1: reviews collapse the day the promise is missed", [
    f"On time {C['review_ontime']:.2f} stars vs late {C['review_late']:.2f}.",
    f"Bad reviews: {pct(C['bad_ontime'],0)} -> {pct(C['bad_late'],0)}.",
    "Being early barely helps; being 1 day late hurts a lot - customers punish a broken promise, not slowness."], "02_review_vs_delay.png")
slide(8, "Insight #2: the statistical evidence", [
    f"H1 lateness -> reviews: Mann-Whitney, rank-biserial r = {T['holm'][0]['Effect']:.2f} (large), Holm p < 0.001.",
    f"Cohen's d = {C['cohen_d']:.2f}; Cramer's V = {C['cramers_v']:.2f}; logit odds ratio of bad review = {C['logit_or']:.1f}.",
    f"OLS (HC3 SE) with controls: late = {C['ols_late_coef']:.2f} stars.",
    "H2-H5 significant but small/negligible effects - effect size, not p-value, decides."], "04_drivers_distance_sellers.png")
slide(9, "Dashboard walkthrough", [
    "Page 1 Executive Summary: KPIs, GMV vs late-rate trend, region view.",
    "Page 2 Drill-down: Region > State > City matrix, categories, seller league.",
    "Page 3 Diagnostics: causal what-if (cut late deliveries by X%), distance and seller diagnostics.",
    "Live demo in Power BI Desktop."], "pbi_page1.png")
slide(10, "Optimization results: before vs after", [
    f"Model size {O['size_mb']['before']:.0f} MB -> {O['size_mb']['after']:.1f} MB (-{(1-O['size_mb']['after']/O['size_mb']['before'])*100:.0f}%, DAX Studio VertiPaq).",
    f"Seller query {O['query_ms']['before']['Q3 Seller league']:.0f} ms -> {O['query_ms']['after']['Q3 Seller league']:.0f} ms (cold cache).",
    f"Official BPA (Tabular Editor 2): {O['bpa_total']['before']} violations / {O['bpa_rules_failed']['before']} rules -> {O['bpa_total']['after']}.",
    "The naive draft even showed the wrong late rate (8.1% vs 6.8%)."], "10_optimization_before_after.png")
slide(11, "Track 4 deep-dive: Bayesian, survival, causal", [
    f"Bayesian A/B: cross-state bad-review rate {pct(B['rate_B'])} vs same-state {pct(B['rate_A'])}; P(worse) = {B['p_B_worse']:.2f}, lift {pct(B['lift_mean'],0)}.",
    f"Survival: median delivery Southeast {S['median_by_region']['Southeast']:.1f} d vs North {S['median_by_region']['North']:.1f} d; Cox C-index {S['c_index']:.2f}, same-state HR {S['hr']['same_state']:.2f}.",
    f"Causal: {K['matched']:,} matched pairs, max SMD {K['max_smd_after']:.3f}; ATT {K['att_review']:.2f} stars; AIPW {K['aipw_review']:.2f}.",
    f"Robust: E-value {K['evalue_bad']:.1f} - a hidden confounder must be far stronger than region (RR {K['rr_region_bench']:.1f}).",
    "Beta-Binomial posterior derived by hand in the appendix."], "08_psm_balance.png")
slide(12, "Recommendations and quantified impact", [
    f"1. SLA for the worst {C['worst_sellers']} sellers.",
    "2. Distance-aware promise dates for N/NE and cross-state.",
    "3. Same-state seller matching in search.",
    f"40% late cut: ~{imp['avoided_late_orders']:,.0f} fewer late orders, ~{imp['avoided_bad_reviews']:,.0f} fewer bad reviews (95% CI {imp['avoided_bad_reviews_lo']:,.0f}-{imp['avoided_bad_reviews_hi']:,.0f}), +{imp['avg_rating_gain']:.2f} stars / year."], "09_impact_whatif.png")
slide(13, "Risks, limitations and next steps", [
    f"Unmeasured confounding (product quality, seller behaviour): checked with an E-value of {K['evalue_bad']:.1f} - robust, but the exact size could still shift.",
    "Impact CIs cover only the causal-effect uncertainty, not whether the 40% cut is achievable.",
    "Repeat purchase is rare (~3%), so revenue impact is small - the value is reputation and ranking.",
    "Data ends in 2018; promise-date logic may have changed since.",
    "Next: 8-week Northeast pilot with a matched control region (difference-in-differences), then roll out."])
slide(14, "Appendix: AI use and reproducibility", [
    "AI (Claude) helped with code scaffolding, debugging and wording; every number comes from my own notebooks and model and was checked by me - see AI_use_log.md.",
    "Reproduce: pip install -r requirements.txt  ->  python run_pipeline.py  (Bronze -> Silver -> Gold -> notebooks -> figures).",
    "Optimization metrics were measured on my own Power BI model: DAX Studio VertiPaq Analyzer, Tabular Editor 2 BPA, Performance Analyzer, cold-cache DMV timings.",
    "GitHub (private): Irtaza-Ghafoor/olist-ids-analytics - notebooks/, pipeline/, PowerBI/ (PBIP), reports/, deliverables/, docs/Fabric_setup.md."])

# ------------------------------------------------------------------ speaker notes (~12-minute script, ~50 s per slide)
NOTES = [
 "(30 s) Good morning. My question is simple: does a late delivery actually CAUSE worse reviews at Olist, and what is fixing it worth? "
 "I built the full pipeline - Fabric Lakehouse, medallion layers, a star schema, Power BI - and Track 4 statistics to answer it.",
 f"(60 s) The answer first. Yes. A late order loses about {abs(K['att_review']):.1f} stars and is {K['att_bad']*100:.0f} points more likely to get a 1-2 star review. "
 f"That is a causal estimate from propensity matching, confirmed by AIPW and robust to hidden confounding (E-value {K['evalue_bad']:.0f}). "
 f"Cutting late orders by 40% avoids about {imp['avoided_bad_reviews']:,.0f} bad reviews a year. My ask: approve a seller SLA pilot in the Northeast.",
 f"(45 s) Context: Olist connects small sellers to buyers across Brazil - {C['orders']:,} orders, R${C['gmv']/1e6:.1f}M GMV. "
 "On-time is above 90%, but the late-rate spikes after every peak, Black Friday 2017 and Feb-Mar 2018, while GMV keeps growing.",
 "(50 s) The data is 9 CSVs, about 1.5 million rows. It was not clean: 814 duplicate review IDs, column typos, a million geolocation rows with points outside Brazil, "
 "orders delivered before they shipped. I fixed these in Silver and locked them with 22 Great Expectations checks - all pass, and they re-run on every data drop.",
 "(50 s) Architecture. Bronze is the raw CSVs in the Fabric Lakehouse, with orders also as a Delta table. Silver is cleaned and validated. "
 "Gold is the star schema. One command, run_pipeline.py, rebuilds everything when the late data drop arrives - including a schema-drift check and de-duplication.",
 "(45 s) The semantic model: two facts at two grains, four dimensions, integer surrogate keys, single-direction one-to-many relationships. "
 "40+ measures in display folders, a Region > State > City hierarchy, and row-level security: five static region roles plus one dynamic role driven by the user's e-mail.",
 f"(50 s) First insight. On-time orders average {C['review_ontime']:.2f} stars, late ones {C['review_late']:.2f}. Bad reviews jump from {pct(C['bad_ontime'],0)} to {pct(C['bad_late'],0)}. "
 "Look at the shape: arriving early barely helps, but one day late hurts a lot. Customers punish a broken promise, not slowness.",
 f"(50 s) Is it real? With 96 thousand orders everything is significant, so I report effect sizes and correct for multiple tests with Holm. "
 f"Lateness to reviews is the only large effect: rank-biserial {T['holm'][0]['Effect']:.2f}, Cohen's d {C['cohen_d']:.2f}. Distance and seller effects are real but small.",
 "(60 s) Live demo. Page 1 is the executive view: KPIs, trend and regions. Page 2 drills Region to State to City and ranks sellers. "
 "Page 3 is diagnostics with the what-if slider - drag it and the avoided bad reviews update from the causal estimate. I'll also show View As Northeast to prove RLS.",
 f"(50 s) Optimization, measured with professional tools. DAX Studio VertiPaq: {O['size_mb']['before']:.0f} MB down to {O['size_mb']['after']:.1f} MB. "
 f"Tabular Editor's official Best Practice Analyzer: {O['bpa_total']['before']} violations down to zero. The seller query went from 538 ms to under 40. "
 "And importantly, the naive model showed the WRONG late rate - 8.1% instead of 6.8% - so optimization was also about correctness.",
 f"(70 s) Track 4 deep dive. Bayesian A/B: cross-state orders are worse with probability {B['p_B_worse']:.2f}. Survival: the North waits much longer, and same-state shipping is faster. "
 f"Causal: {K['matched']:,} matched pairs, all covariates balanced, ATT {K['att_review']:.2f} stars, AIPW agrees. "
 f"The E-value of {K['evalue_bad']:.0f} means a hidden confounder would need a risk ratio of {K['evalue_bad']:.0f} with both lateness and bad reviews - our strongest measured confounder is {K['rr_region_bench']:.1f}.",
 f"(50 s) Three levers: an SLA for the {C['worst_sellers']} worst sellers, who create {pct(C['worst_sellers_share'],0)} of late items; distance-aware promise dates; "
 f"and same-state seller matching. A 40% cut avoids about {imp['avoided_bad_reviews']:,.0f} bad reviews a year, with a 95% interval of {imp['avoided_bad_reviews_lo']:,.0f} to {imp['avoided_bad_reviews_hi']:,.0f}.",
 "(45 s) Honest limits. Revenue impact is small because only 3% of customers buy twice - the value is rating and ranking. The interval covers effect uncertainty, not execution risk. "
 "Data ends in 2018. So the next step is an 8-week pilot with a matched control region, read with difference-in-differences.",
 "(30 s) Finally, AI use. Claude helped with code and wording; every number comes from my own notebooks and model, and the AI log lists where it was wrong and how I caught it. "
 "Everything is reproducible from the GitHub repo with one command. Thank you - happy to take questions.",
]
for sl, n in zip(prs.slides, NOTES): sl.notes_slide.notes_text_frame.text = n
prs.save(f"{OUT}/3_Executive_Deck_Irtaza_Ahmed.pptx")
print("done", os.listdir(OUT))
