from nbtools import build
import os
HERE = os.path.dirname(os.path.abspath(__file__))
NB = os.path.join(os.path.dirname(HERE), "notebooks", "04_track4_data_science_stats.ipynb")

cells = [
("md", """
# 04 · Specialization Track 4: Data Science (math & stats)
The core analysis showed a strong *association* between late delivery and bad reviews. This notebook asks harder questions:

| # | Method | Question |
|---|---|---|
| 1 | Hypothesis testing with effect sizes (+ Holm correction, bootstrap CIs) | Which delivery factors matter, and how much? |
| 2 | **Bayesian A/B reanalysis** | Do cross-state shipments really produce more bad reviews, and how sure are we? |
| 3 | **Survival analysis** (Kaplan-Meier, log-rank, Cox PH) | How long until an order arrives, and what slows it down? |
| 4 | **Causal inference** (propensity-score matching + doubly-robust AIPW) | Does lateness *cause* bad reviews and lost repeat business? |
| 5 | Business impact model | What is fixing it worth in R$? |

The hand derivation of the Beta-Binomial posterior (used in §2) is in the technical appendix and is checked numerically below.
"""),
("code", """
import sys; sys.path.insert(0, "../pipeline")
import pandas as pd, numpy as np, matplotlib.pyplot as plt, json, warnings
from scipy import stats
import statsmodels.api as sm, statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
from lifelines import KaplanMeierFitter, CoxPHFitter
from lifelines.statistics import multivariate_logrank_test
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
import style; style.apply(); from style import NAVY, TEAL, CORAL, GOLD, GREY, PALETTE
warnings.filterwarnings("ignore"); rng = np.random.default_rng(42)
G = "../data/gold"
fo = pd.read_parquet(f"{G}/fact_orders.parquet"); fi = pd.read_parquet(f"{G}/fact_order_items.parquet")
dc = pd.read_parquet(f"{G}/dim_customer.parquet"); ds = pd.read_parquet(f"{G}/dim_seller.parquet")
dp = pd.read_parquet(f"{G}/dim_product.parquet")

# one analysis row per order, with order-level covariates
first_item = fi.sort_values("order_item_id").drop_duplicates("order_id")
agg = fi.groupby("order_id").agg(distance_km=("distance_km","mean"))
o = (fo.merge(dc[["customer_key","customer_unique_id","customer_state","customer_region"]], on="customer_key")
       .merge(first_item[["order_id","seller_key","product_key"]], on="order_id", how="left")
       .merge(agg, on="order_id", how="left")
       .merge(ds[["seller_key","seller_state"]], on="seller_key", how="left")
       .merge(dp[["product_key","category","product_weight_g","product_volume_cm3"]], on="product_key", how="left"))
o["purchase_date"] = pd.to_datetime(o.purchase_date_key.astype(str))
o["same_state"] = o.customer_state == o.seller_state
seller_vol = fi.groupby("seller_key").size(); o["seller_volume"] = o.seller_key.map(seller_vol)
d = o[o.is_delivered & o.review_score.notna()].dropna(subset=["distance_km","product_weight_g"]).copy()
d["late"] = d.is_late.astype(int); d["review"] = d.review_score.astype(int); d["bad"] = (d.review <= 2).astype(int)
print(f"Analysis set: {len(d):,} delivered & reviewed orders")
"""),
("md", """
## 1. Hypothesis tests with effect sizes
Several hypotheses are tested at once, so p-values are adjusted with **Holm-Bonferroni** to control the family-wise error rate.
Each result comes with an effect size and a **bootstrap 95% confidence interval**.
"""),
("code", """
def boot_ci(f, *arrs, n=2000):
    vals = [f(*[a[rng.integers(0, len(a), len(a))] for a in arrs]) for _ in range(n)]
    return np.percentile(vals, [2.5, 97.5])

rows = []
a, b = d[d.late==1].review.to_numpy(), d[d.late==0].review.to_numpy()
U, p = stats.mannwhitneyu(a, b); r = 1-2*U/(len(a)*len(b))
lo, hi = boot_ci(lambda x, y: y.mean()-x.mean(), a, b)
rows.append(["H1 Late orders get lower reviews", "Mann-Whitney U", p, "rank-biserial r", r, f"Δmean {b.mean()-a.mean():.2f} [{lo:.2f}, {hi:.2f}]"])

groups = [g.delivery_days.to_numpy() for _, g in d.groupby("customer_region")]
H, p = stats.kruskal(*groups); eps2 = (H - len(groups) + 1)/(len(d) - len(groups))
rows.append(["H2 Delivery time differs by region", "Kruskal-Wallis", p, "epsilon²", eps2, ""])

a, b = d[~d.same_state].late.to_numpy(), d[d.same_state].late.to_numpy()
ct = [[a.sum(), len(a)-a.sum()], [b.sum(), len(b)-b.sum()]]; chi2, p, *_ = stats.chi2_contingency(ct)
h = 2*np.arcsin(np.sqrt(a.mean())) - 2*np.arcsin(np.sqrt(b.mean()))
lo, hi = boot_ci(lambda x, y: x.mean()-y.mean(), a, b)
rows.append(["H3 Cross-state orders are late more often", "Chi-square", p, "Cohen's h", h, f"Δ late {a.mean()-b.mean():.1%} [{lo:.1%}, {hi:.1%}]"])

rho, p = stats.spearmanr(d.freight_value/d.item_value.clip(lower=1), d.review)
rows.append(["H4 Higher freight share → lower review", "Spearman", p, "rho", rho, ""])

rho, p = stats.spearmanr(d.promised_days, d.late)
rows.append(["H5 Longer promises → fewer late orders", "Spearman", p, "rho", rho, ""])

T = pd.DataFrame(rows, columns=["Hypothesis","Test","p_raw","Effect measure","Effect","Diff [95% CI]"])
T["p_holm"] = multipletests(T.p_raw, method="holm")[1]
T["Reject H0"] = T.p_holm < 0.05
T["Magnitude"] = T.apply(lambda x: "large" if abs(x.Effect)>=.5 else "medium" if abs(x.Effect)>=.3 else "small" if abs(x.Effect)>=.1 else "negligible", axis=1)
T.style.format({"p_raw":"{:.1e}","p_holm":"{:.1e}","Effect":"{:.3f}"})
"""),
("md", """
**Reading:** every test is significant, but only H1 has a *large* effect. H4 and H5 are significant yet negligible.
This is why the effect size matters more than the p-value with n ≈ 95k.

## 2. Bayesian A/B reanalysis: same-state vs cross-state shipping
Treat the shipping route as a natural A/B test. **A** = seller and customer in the same state, **B** = different states.
Metric = bad-review rate (1–2 stars).

Prior: `Beta(1, 1)` (uniform). With *k* bad reviews in *n* orders the posterior is
**`Beta(1 + k, 1 + n − k)`** (derived by hand in the appendix). Posterior draws then give P(B worse than A),
the relative lift with a credible interval, and the expected loss of choosing each option.
"""),
("code", """
A, B = d[d.same_state], d[~d.same_state]
kA, nA, kB, nB = A.bad.sum(), len(A), B.bad.sum(), len(B)
a0 = b0 = 1
postA, postB = stats.beta(a0+kA, b0+nA-kA), stats.beta(a0+kB, b0+nB-kB)
sA, sB = postA.rvs(200_000, random_state=1), postB.rvs(200_000, random_state=2)
lift = sB/sA - 1
bay = pd.Series({
  "A (same state): bad-review rate": f"{kA/nA:.2%}  (n={nA:,})",
  "B (cross state): bad-review rate": f"{kB/nB:.2%}  (n={nB:,})",
  "Posterior mean A / B": f"{postA.mean():.2%} / {postB.mean():.2%}",
  "95% credible interval of lift (B vs A)": f"{np.percentile(lift,2.5):.1%} to {np.percentile(lift,97.5):.1%}",
  "P(B has more bad reviews than A)": f"{(sB > sA).mean():.4f}",
  "Expected loss if we pick B (pp)": f"{np.maximum(sB-sA,0).mean()*100:.3f}",
})
# check the hand-derived posterior mean (1+k)/(2+n) against the library
assert abs(postA.mean() - (1+kA)/(2+nA)) < 1e-12
# frequentist comparison
from statsmodels.stats.proportion import proportions_ztest
z, pz = proportions_ztest([kB, kA], [nB, nA]); bay["Frequentist z-test p-value"] = f"{pz:.1e}"

fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
x = np.linspace(min(sA.min(), sB.min()), max(sA.max(), sB.max()), 400)
ax[0].plot(x*100, postA.pdf(x), color=TEAL, lw=2.5, label="A: same state"); ax[0].fill_between(x*100, postA.pdf(x), color=TEAL, alpha=.2)
ax[0].plot(x*100, postB.pdf(x), color=CORAL, lw=2.5, label="B: cross state"); ax[0].fill_between(x*100, postB.pdf(x), color=CORAL, alpha=.2)
ax[0].set_title("Posterior of the bad-review rate"); ax[0].set_xlabel("% bad reviews"); ax[0].legend(); ax[0].set_yticks([])
ax[1].hist(lift*100, bins=80, color=NAVY); ax[1].axvline(0, color=CORAL, ls="--")
ax[1].set_title("Posterior of relative lift, B vs A"); ax[1].set_xlabel("% more bad reviews in B"); ax[1].set_yticks([])
style.save(fig, "05_bayesian_ab"); plt.show()
bay.to_frame("value")
"""),
("code", """
# Sensitivity: does a sceptical prior change the conclusion? Prior centred on the overall rate, worth 1,000 orders.
p0, w = d.bad.mean(), 1000
for name, (a0, b0) in {"uniform Beta(1,1)": (1, 1), "sceptical (1,000 pseudo-orders)": (p0*w, (1-p0)*w)}.items():
    sa = stats.beta(a0+kA, b0+nA-kA).rvs(100_000, random_state=3); sb = stats.beta(a0+kB, b0+nB-kB).rvs(100_000, random_state=4)
    print(f"{name:32s} P(B worse) = {(sb > sa).mean():.4f}   median lift = {np.median(sb/sa-1):.1%}")
"""),
("md", """
## 3. Survival analysis: time to delivery
"Survival" here means *still waiting for the parcel*. The event is delivery, and time is days since purchase.
Orders that were shipped but never delivered by the data cut-off are **right-censored**, not thrown away.
"""),
("code", """
cut = o.purchase_date.max()
sv = o[o.order_status.isin(["delivered","shipped"])].copy()
deliv_ts = pd.to_datetime(sv.delivered_date_key.astype("string"), format="%Y%m%d", errors="coerce")
sv["event"] = sv.is_delivered.astype(int)
sv["T"] = np.where(sv.event==1, sv.delivery_days, (cut - sv.purchase_date).dt.days)
sv = sv[(sv["T"] > 0) & sv["T"].notna()]
print(f"{len(sv):,} orders, {1-sv.event.mean():.2%} censored")

fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
kmf = KaplanMeierFitter()
med = {}
for i, (reg, g) in enumerate(sv.groupby("customer_region")):
    kmf.fit(g["T"], g.event, label=reg); kmf.plot_survival_function(ax=ax[0], ci_show=False, color=PALETTE[i], lw=2)
    med[reg] = kmf.median_survival_time_
ax[0].set_xlim(0, 45); ax[0].set_title("Kaplan-Meier: share of orders still not delivered"); ax[0].set_xlabel("Days since purchase")
ax[0].set_ylabel("P(not yet delivered)")
lr = multivariate_logrank_test(sv["T"], sv.customer_region, sv.event)
kmf.fit(sv["T"], sv.event);
on_promise = 1 - kmf.survival_function_at_times(sv.promised_days.median()).iloc[0]
pd.Series(med, name="median days").round(1).plot.barh(ax=ax[1], color=NAVY)
ax[1].set_title("Median delivery time by region"); ax[1].set_xlabel("days")
style.save(fig, "06_kaplan_meier"); plt.show()
print(f"Log-rank test across regions: χ² = {lr.test_statistic:,.0f}, p = {lr.p_value:.1e}")
print(f"Overall median delivery: {kmf.median_survival_time_:.0f} days; by the median promise "
      f"({sv.promised_days.median():.0f} days) {on_promise:.1%} of orders have arrived")
"""),
("code", """
cx = sv.dropna(subset=["distance_km","product_weight_g","freight_value"]).copy()
cx = cx.assign(distance_1000km=cx.distance_km/1000, log_weight=np.log1p(cx.product_weight_g),
               log_freight=np.log1p(cx.freight_value), same_state=cx.same_state.astype(int),
               items=cx.items_count.clip(upper=5), q4_peak=cx.purchase_date.dt.month.isin([11,12]).astype(int))
cx = pd.concat([cx, pd.get_dummies(cx.customer_region, prefix="reg", drop_first=True, dtype=int)], axis=1)
cols = ["T","event","distance_1000km","log_weight","log_freight","same_state","items","q4_peak"] + [c for c in cx if c.startswith("reg_")]
cph = CoxPHFitter(penalizer=0.01).fit(cx[cols].sample(40000, random_state=7), "T", "event")
hr = cph.summary[["exp(coef)","exp(coef) lower 95%","exp(coef) upper 95%","p"]].rename(columns={"exp(coef)":"Hazard ratio"})
fig, ax = plt.subplots(figsize=(8, 3.8))
hs = hr.sort_values("Hazard ratio")
ax.errorbar(hs["Hazard ratio"], hs.index, xerr=[hs["Hazard ratio"]-hs["exp(coef) lower 95%"], hs["exp(coef) upper 95%"]-hs["Hazard ratio"]],
            fmt="o", color=NAVY, ecolor=GREY, capsize=3)
ax.axvline(1, color=CORAL, ls="--"); ax.set_title("Cox model: what speeds up (HR>1) or slows down (HR<1) delivery")
style.save(fig, "07_cox_hazard_ratios"); plt.show()
print(f"Concordance index: {cph.concordance_index_:.3f}")
hr.round(3)
"""),
("md", """
**Reading the hazard ratios:** HR < 1 means a lower "delivery rate", so slower delivery. Every extra 1,000 km
and every non-Southeast region slows delivery; a same-state seller speeds it up.

## 4. Causal inference: does lateness *cause* bad reviews?
The comparison late vs on-time is confounded: late orders travel further, are heavier, and cluster in some regions and
months, and those factors may annoy customers on their own. We estimate the **average treatment effect on the treated
(ATT)** of being late with two methods:

1. **Propensity-score matching (PSM):** a logistic model gives each order its probability of being late from the
   confounders. Each late order is matched to the most similar on-time order (1:1 nearest neighbour, caliper 0.2 SD).
2. **AIPW (doubly robust):** combines the propensity model with an outcome model. It stays unbiased if *either* model is right.
"""),
("code", """
C = d.assign(log_value=np.log1p(d.item_value), log_freight=np.log1p(d.freight_value), log_weight=np.log1p(d.product_weight_g),
             log_volume=np.log1p(d.product_volume_cm3.fillna(0)), log_seller_vol=np.log1p(d.seller_volume),
             dist=d.distance_km/1000, same_state=d.same_state.astype(int), month=d.purchase_date.dt.to_period("M").astype(str),
             promised=d.promised_days.astype(float))
top_cats = C.category.value_counts().index[:15]; C["cat"] = C.category.where(C.category.isin(top_cats), "Other")
num = ["log_value","log_freight","log_weight","log_volume","log_seller_vol","dist","same_state","items_count","promised"]
Xc = pd.concat([C[num].astype(float), pd.get_dummies(C[["customer_region","month","cat"]], drop_first=True, dtype=float)], axis=1)
Xs = (Xc - Xc.mean())/Xc.std().replace(0, 1)
ps_model = LogisticRegression(max_iter=2000, C=1.0).fit(Xs, C.late)
C["ps"] = ps_model.predict_proba(Xs)[:,1]; C["logit_ps"] = np.log(C.ps/(1-C.ps))

# 1:1 nearest-neighbour matching on the logit of the propensity score, with caliper
t, c = C[C.late==1], C[C.late==0]
cal = 0.2*C.logit_ps.std()
nn = NearestNeighbors(n_neighbors=1).fit(c[["logit_ps"]])
dist, idx = nn.kneighbors(t[["logit_ps"]])
keep = dist[:,0] <= cal
mt, mc = t[keep], c.iloc[idx[keep,0]]
print(f"Matched {keep.sum():,} of {len(t):,} late orders ({keep.mean():.1%}); caliper = {cal:.3f}")

def smd(x1, x0): return (x1.mean()-x0.mean())/np.sqrt((x1.var()+x0.var())/2)
bal = pd.DataFrame({"before": [smd(t[v], c[v]) for v in num], "after": [smd(mt[v], mc[v]) for v in num]}, index=num)
fig, ax = plt.subplots(figsize=(7.5, 3.8))
ax.scatter(bal.before.abs(), bal.index, color=CORAL, label="before matching", s=40)
ax.scatter(bal.after.abs(), bal.index, color=TEAL, label="after matching", s=40)
ax.axvline(0.1, color=GREY, ls="--"); ax.text(0.105, -0.6, "0.1 = balanced", color=GREY)
ax.set_title("Covariate balance (|standardised mean difference|)"); ax.legend(loc="lower right")
style.save(fig, "08_psm_balance"); plt.show()
bal.round(3)
"""),
("code", """
def att_psm(outcome):
    diff = mt[outcome].to_numpy() - mc[outcome].to_numpy()
    bs = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
    return diff.mean(), *np.percentile(bs, [2.5, 97.5])

def att_aipw(outcome):
    # outcome model fitted on controls, propensity from above (ATT version of the doubly-robust estimator)
    from sklearn.linear_model import Ridge
    m0 = LogisticRegression(max_iter=2000).fit(Xs[C.late==0], C.loc[C.late==0, outcome]) if C[outcome].nunique()==2 \\
         else Ridge(alpha=1.0).fit(Xs[C.late==0], C.loc[C.late==0, outcome])
    mu0 = m0.predict_proba(Xs)[:,1] if hasattr(m0, "predict_proba") else m0.predict(Xs)
    e, T_, Y = C.ps.clip(0.01, 0.99).to_numpy(), C.late.to_numpy(), C[outcome].to_numpy()
    psi = (T_*(Y-mu0) - (1-T_)*e/(1-e)*(Y-mu0))
    return psi.sum()/T_.sum()

res = []
for out, label in [("review", "Review score (stars)"), ("bad", "P(1-2 star review)")]:
    est, lo, hi = att_psm(out)
    naive = C[C.late==1][out].mean() - C[C.late==0][out].mean()
    res.append([label, naive, est, lo, hi, att_aipw(out)])
causal = pd.DataFrame(res, columns=["Outcome","Naive difference","ATT (PSM)","PSM 95% low","PSM 95% high","ATT (AIPW)"])
causal.round(3)
"""),
("md", """
## 4b. Sensitivity to unmeasured confounding (E-value)
PSM and AIPW only adjust for *measured* confounders. The **E-value** (VanderWeele & Ding, 2017) asks how strong a hidden confounder
(e.g. product quality, seller behaviour) would have to be to explain the effect away entirely. It is the minimum risk ratio that confounder
would need with **both** lateness and bad reviews.

* Binary outcome: `E = RR + sqrt(RR*(RR-1))`, using the matched risk ratio of a 1-2 star review.
* Review score (continuous): convert the standardised effect `d` to `RR ~ exp(0.91*d)`.
* The E-value of the CI bound nearest to 1 says how strong confounding must be to make the effect non-significant.
"""),
("code", """
def e_value(rr):
    rr = 1/rr if rr < 1 else rr
    return rr + np.sqrt(rr*(rr-1))
p0 = mc.bad.mean(); p1 = mt.bad.mean()
rr_bad = p1/p0; rr_bad_lo = (p0 + causal.loc[1,"PSM 95% low"])/p0
sd_rev = C.review.std()
rr_rev = np.exp(0.91*abs(causal.loc[0,"ATT (PSM)"])/sd_rev); rr_rev_lo = np.exp(0.91*abs(causal.loc[0,"PSM 95% high"])/sd_rev)
# benchmark: how strongly does the strongest MEASURED confounder relate to lateness?
nne = C.customer_region.isin(["North","Northeast"])
rr_region = C.late[nne].mean()/C.late[~nne].mean()
far = C.dist >= C.dist.quantile(0.75); rr_dist = C.late[far].mean()/C.late[~far].mean()
sens = pd.DataFrame([
    ["P(1-2 star review)", rr_bad, e_value(rr_bad), e_value(rr_bad_lo)],
    ["Review score (stars)", rr_rev, e_value(rr_rev), e_value(rr_rev_lo)]],
    columns=["Outcome", "Risk ratio", "E-value (estimate)", "E-value (CI bound)"])
print(f"Matched bad-review rate: late {p1:.1%} vs on-time {p0:.1%}")
print(f"Benchmark - strongest measured confounders vs lateness: North/Northeast RR {rr_region:.2f}, top-quartile distance RR {rr_dist:.2f}")
sens.round(2)
"""),
("md", """
**Reading the E-value:** to wipe out the bad-review effect, a hidden confounder would need a risk ratio of about the E-value above with *both*
lateness and bad reviews, after everything already matched on. That is far stronger than the strongest measured confounders (region and distance,
benchmarked above). The causal conclusion is therefore **robust**; only its exact size is uncertain.
"""),
("code", """
# Repeat purchase: first orders only, since that is the decision a customer makes after the experience
fo_c = o.sort_values("purchase_date")
n_orders = fo_c.groupby("customer_unique_id").order_id.count()
firsts = fo_c.drop_duplicates("customer_unique_id")
firsts = firsts[firsts.order_id.isin(C.order_id)]
R = C.set_index("order_id").loc[firsts.order_id].reset_index()
R["repeat"] = firsts.set_index("order_id").customer_unique_id.map(n_orders).reindex(R.order_id).gt(1).astype(int).to_numpy()
ps_r = R.logit_ps.to_numpy(); tr = R[R.late==1]; co = R[R.late==0]
nn2 = NearestNeighbors(n_neighbors=1).fit(co[["logit_ps"]]); dd2, ii2 = nn2.kneighbors(tr[["logit_ps"]]); k2 = dd2[:,0] <= cal
diff = tr.repeat.to_numpy()[k2] - co.repeat.to_numpy()[ii2[k2,0]]
bs = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
att_repeat, rep_lo, rep_hi = diff.mean(), *np.percentile(bs, [2.5, 97.5])
print(f"Repeat-purchase rate: on-time first order {co.repeat.mean():.2%}, late first order {tr.repeat.mean():.2%}")
print(f"ATT of a late first order on repeat purchase: {att_repeat*100:+.2f} pp  (95% CI {rep_lo*100:+.2f} to {rep_hi*100:+.2f})")
"""),
("md", """
**Interpretation**
* After matching, all confounders are balanced (|SMD| < 0.1), and both estimators agree: lateness **causes** a drop of
  about two stars and a large jump in the chance of a 1–2 star review. This is not explained by distance, size, region or season.
* The effect on repeat purchase is small and uncertain. Olist's repeat rate is ~3% anyway, so the business cost
  is mainly **reputation** (marketplace rating and seller ranking), plus a smaller loss of future orders.
* Unobserved confounders (e.g. product quality) are handled by the E-value sensitivity analysis in 4b: a hidden confounder would need to be far stronger than region or distance to explain the effect away.

## 5. Business impact model (what-if)
"""),
("code", """
late_rate = C.late.mean()
pdts = pd.to_datetime(fo.purchase_date_key.astype(str))
orders_year = float(((pdts >= "2017-09-01") & (pdts < "2018-09-01")).sum())   # latest full 12 months = current run-rate
print(f"Run-rate: {orders_year:,.0f} orders in the last 12 full months; late rate {late_rate:.2%}")
aov = fo.payment_value.mean()
ate_bad = causal.loc[1, "ATT (PSM)"]; ate_review = causal.loc[0, "ATT (PSM)"]
def impact(reduction):
    avoided_late = orders_year*late_rate*reduction
    return dict(reduction=reduction, avoided_late_orders=avoided_late,
                avoided_bad_reviews=avoided_late*ate_bad,
                avoided_bad_reviews_lo=avoided_late*causal.loc[1,"PSM 95% low"],
                avoided_bad_reviews_hi=avoided_late*causal.loc[1,"PSM 95% high"],
                avg_rating_gain=late_rate*reduction*(-ate_review),
                avg_rating_gain_lo=late_rate*reduction*(-causal.loc[0,"PSM 95% high"]),
                avg_rating_gain_hi=late_rate*reduction*(-causal.loc[0,"PSM 95% low"]),
                retained_repeat_orders=avoided_late*max(-att_repeat, 0),
                retained_revenue_R=avoided_late*max(-att_repeat, 0)*aov)
imp = pd.DataFrame([impact(r) for r in [0.1, 0.25, 0.4, 0.5]])
fig, ax = plt.subplots(figsize=(8, 3.4))
ax.bar((imp.reduction*100).astype(int).astype(str)+"%", imp.avoided_bad_reviews, color=TEAL,
       yerr=[imp.avoided_bad_reviews-imp.avoided_bad_reviews_lo, imp.avoided_bad_reviews_hi-imp.avoided_bad_reviews], capsize=6, ecolor=NAVY)
for i, (v, h) in enumerate(zip(imp.avoided_bad_reviews, imp.avoided_bad_reviews_hi)): ax.text(i, h + 25, f"{v:,.0f}", ha="center", va="bottom", color=NAVY, fontweight="bold")
ax.set_ylim(0, imp.avoided_bad_reviews_hi.max()*1.15)
ax.set_title("Bad reviews avoided per year by cutting late deliveries (error bars: 95% CI of the causal effect)"); ax.set_xlabel("Reduction in late deliveries")
style.save(fig, "09_impact_whatif"); plt.show()
imp.round(3)
"""),
("code", """
out = dict(holm=T[["Hypothesis","p_holm","Effect measure","Effect","Magnitude"]].to_dict("records"),
           bayes=dict(rate_A=kA/nA, rate_B=kB/nB, p_B_worse=float((sB > sA).mean()),
                      lift_mean=float(lift.mean()), lift_lo=float(np.percentile(lift,2.5)), lift_hi=float(np.percentile(lift,97.5)),
                      nA=int(nA), nB=int(nB)),
           survival=dict(median_days=float(kmf.median_survival_time_), median_by_region={k: float(v) for k, v in med.items()},
                         logrank_chi2=float(lr.test_statistic), c_index=float(cph.concordance_index_),
                         hr={k: float(v) for k, v in hr["Hazard ratio"].items()}),
           causal=dict(matched=int(keep.sum()), treated=int(len(t)), max_smd_after=float(bal.after.abs().max()),
                       att_review=float(causal.loc[0,"ATT (PSM)"]), att_review_ci=[float(causal.loc[0,"PSM 95% low"]), float(causal.loc[0,"PSM 95% high"])],
                       att_bad=float(causal.loc[1,"ATT (PSM)"]), att_bad_ci=[float(causal.loc[1,"PSM 95% low"]), float(causal.loc[1,"PSM 95% high"])],
                       aipw_review=float(causal.loc[0,"ATT (AIPW)"]), aipw_bad=float(causal.loc[1,"ATT (AIPW)"]),
                       naive_review=float(causal.loc[0,"Naive difference"]),
                       rr_bad=float(rr_bad), evalue_bad=float(e_value(rr_bad)), evalue_bad_ci=float(e_value(rr_bad_lo)),
                       rr_review=float(rr_rev), evalue_review=float(e_value(rr_rev)), evalue_review_ci=float(e_value(rr_rev_lo)),
                       rr_region_bench=float(rr_region), rr_dist_bench=float(rr_dist),
                       att_repeat=float(att_repeat), att_repeat_ci=[float(rep_lo), float(rep_hi)]),
           impact=imp.to_dict("records"), orders_2017=orders_year, aov=float(aov), late_rate=float(late_rate))
json.dump(out, open("../reports/track4_results.json","w"), indent=2, default=float)
print("saved reports/track4_results.json")
"""),
]
build(NB, cells, timeout=3600)
