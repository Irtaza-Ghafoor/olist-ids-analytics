from nbtools import build
import os
HERE = os.path.dirname(os.path.abspath(__file__))
NB = os.path.join(os.path.dirname(HERE), "notebooks", "03_core_analysis_delivery_vs_reviews.ipynb")

cells = [
("md", """
# 03 · Core Analysis: Do late deliveries hurt customer satisfaction?
**Business question (core track):** *How much do delivery delays affect review scores and repeat purchases at Olist,
and where are delays concentrated?*

Approach: EDA ➜ formal hypothesis tests ➜ regression with controls.
"""),
("code", """
import sys; sys.path.insert(0, "../pipeline")
import pandas as pd, numpy as np, matplotlib.pyplot as plt, seaborn as sns
from scipy import stats
import statsmodels.formula.api as smf
import style; style.apply()
from style import NAVY, TEAL, CORAL, GOLD, GREY
G = "../data/gold"
fo = pd.read_parquet(f"{G}/fact_orders.parquet"); fi = pd.read_parquet(f"{G}/fact_order_items.parquet")
dc = pd.read_parquet(f"{G}/dim_customer.parquet"); dp = pd.read_parquet(f"{G}/dim_product.parquet")
ds = pd.read_parquet(f"{G}/dim_seller.parquet"); dd = pd.read_parquet(f"{G}/dim_date.parquet")
fo = fo.merge(dc[["customer_key","customer_unique_id","customer_state","customer_region"]], on="customer_key")
fo["purchase_date"] = pd.to_datetime(fo.purchase_date_key.astype(str))
d = fo[fo.is_delivered & fo.review_score.notna()].copy()
d["is_late"] = d.is_late.astype(bool); d["review_score"] = d.review_score.astype(int)
d["bad_review"] = d.review_score <= 2
print(f"{len(d):,} delivered orders with a review")
"""),
("md", "## 1. Exploratory analysis"),
("code", """
m = fo[fo.purchase_date >= "2017-01-01"].set_index("purchase_date").resample("MS").agg(
        orders=("order_id","count"), gmv=("item_value","sum"))
m = m[m.index < "2018-09-01"]
late_m = d.set_index("purchase_date").resample("MS").is_late.mean().reindex(m.index)
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.bar(m.index, m.gmv/1e6, width=20, color=TEAL, label="GMV (R$ M)")
ax.set_ylabel("GMV (R$ millions)")
ax2 = ax.twinx(); ax2.plot(late_m.index, late_m*100, color=CORAL, lw=2.5, marker="o", ms=4, label="Late %")
ax2.set_ylabel("Late deliveries (%)", color=CORAL); ax2.grid(False); ax2.spines["right"].set_visible(True)
ax.set_title("Olist grew fast in 2017-18, and late deliveries spiked with the volume")
fig.legend(loc="upper left", bbox_to_anchor=(0.07, 0.86)); style.save(fig, "01_gmv_and_late_rate"); plt.show()
"""),
("code", """
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
dist = pd.crosstab(d.is_late, d.review_score, normalize="index")*100
dist.index = ["On time", "Late"]
dist.T.plot.bar(ax=axes[0], color=[TEAL, CORAL], width=0.75, rot=0)
axes[0].set_title("Review score distribution"); axes[0].set_xlabel("Review score"); axes[0].set_ylabel("% of orders")
g = d.assign(bucket=pd.cut(d.delay_days, [-200,-15,-8,-1,0,3,7,14,30,200],
            labels=["<-14","-14 to -8","-7 to -1","0","1-3","4-7","8-14","15-30",">30"]))
s = g.groupby("bucket", observed=True).review_score.mean()
axes[1].plot(s.index.astype(str), s.values, marker="o", color=NAVY, lw=2.5)
axes[1].axvline(3.5, color=CORAL, ls="--"); axes[1].text(3.6, 4.4, "promised date", color=CORAL)
axes[1].set_title("Avg review vs days late (negative = early)"); axes[1].set_xlabel("Days vs promised date"); axes[1].set_ylim(1, 5)
style.save(fig, "02_review_vs_delay"); plt.show()
"""),
("code", """
st = d.groupby("customer_state").agg(orders=("order_id","count"), late_rate=("is_late","mean"),
                                     avg_days=("delivery_days","mean"), review=("review_score","mean"))
st = st[st.orders >= 300].sort_values("late_rate", ascending=False)
fig, ax = plt.subplots(figsize=(10, 3.8))
cols = [CORAL if x > d.is_late.mean()*1.5 else TEAL for x in st.late_rate]
ax.bar(st.index, st.late_rate*100, color=cols)
ax.axhline(d.is_late.mean()*100, color=NAVY, ls="--"); ax.text(len(st)-1, d.is_late.mean()*100+0.4, "national avg", ha="right", color=NAVY)
ax.set_title("Late-delivery rate by customer state (states with 300+ orders)"); ax.set_ylabel("% late")
style.save(fig, "03_late_by_state"); plt.show()
st.round(3).head(10)
"""),
("md", """
## 2. Hypothesis tests
**H₀:** late and on-time orders have the same review-score distribution.
**H₁:** late orders get lower scores.

Review scores are ordinal (1–5) and far from normal, so the primary test is the **Mann-Whitney U** test.
A **chi-square** test checks the share of bad reviews (1–2 stars). Effect sizes are reported with every p-value,
because with 95k orders even a tiny effect would be "significant".
"""),
("code", """
late, ontime = d[d.is_late].review_score, d[~d.is_late].review_score
U, p_mw = stats.mannwhitneyu(late, ontime, alternative="less")
rank_biserial = 1 - 2*U/(len(late)*len(ontime))
pooled = np.sqrt(((len(late)-1)*late.var() + (len(ontime)-1)*ontime.var())/(len(late)+len(ontime)-2))
cohen_d = (ontime.mean() - late.mean())/pooled
ct = pd.crosstab(d.is_late, d.bad_review); chi2, p_chi, _, _ = stats.chi2_contingency(ct)
cramers_v = np.sqrt(chi2/len(d))
rr = d[d.is_late].bad_review.mean()/d[~d.is_late].bad_review.mean()
tests = pd.DataFrame([
 ["Mean review (on time / late)", f"{ontime.mean():.2f} / {late.mean():.2f}", ""],
 ["Mann-Whitney U (one-sided)", f"p = {p_mw:.1e}", f"rank-biserial r = {rank_biserial:.2f}"],
 ["Cohen's d", f"{cohen_d:.2f}", "large (> 0.8)" if cohen_d > .8 else "medium"],
 ["Bad-review rate (on time / late)", f"{d[~d.is_late].bad_review.mean():.1%} / {d[d.is_late].bad_review.mean():.1%}", f"relative risk = {rr:.1f}x"],
 ["Chi-square (late x bad review)", f"χ² = {chi2:,.0f}, p = {p_chi:.1e}", f"Cramér's V = {cramers_v:.2f}"],
], columns=["Test","Result","Effect size"])
tests
"""),
("md", """
## 3. Regression with controls
Late orders might simply be bigger, more expensive or in remote states. An OLS model controls for those factors
(robust HC3 standard errors), and a logistic model does the same for the chance of a bad review.
"""),
("code", """
items_o = fi.groupby("order_id").agg(distance_km=("distance_km","mean"))
X = d.merge(items_o, on="order_id", how="left")
X["log_value"] = np.log1p(X.item_value); X["log_freight"] = np.log1p(X.freight_value)
X["month"] = X.purchase_date.dt.to_period("M").astype(str)
X = X.dropna(subset=["distance_km"]); X["dist_1000km"] = X.distance_km/1000
ols = smf.ols("review_score ~ is_late + log_value + log_freight + items_count + sellers_count + dist_1000km"
              " + C(customer_region) + C(month)", data=X).fit(cov_type="HC3")
logit = smf.logit("bad_review ~ is_late + log_value + log_freight + items_count + sellers_count + dist_1000km"
                  " + C(customer_region)", data=X.assign(bad_review=X.bad_review.astype(int))).fit(disp=0)
coef = ols.params["is_late[T.True]"]; ci = ols.conf_int().loc["is_late[T.True]"]
OR = np.exp(logit.params["is_late[T.True]"])
print(f"OLS: being late lowers the review by {coef:.2f} stars (95% CI {ci[0]:.2f} to {ci[1]:.2f}), holding the controls fixed")
print(f"Logit: being late multiplies the odds of a 1-2 star review by {OR:.1f}x")
print(f"R² = {ols.rsquared:.3f}, n = {int(ols.nobs):,}")
"""),
("md", "## 4. Does it cost repeat business?"),
("code", """
first = fo.sort_values("purchase_date").groupby("customer_unique_id").first()
n_orders = fo.groupby("customer_unique_id").order_id.count()
first = first[first.is_delivered].assign(repeat=n_orders.reindex(first[first.is_delivered].index) > 1)
first["is_late"] = first.is_late.astype(bool)
rep = first.groupby("is_late").repeat.agg(["mean","count"])
from statsmodels.stats.proportion import proportions_ztest
zs, pz = proportions_ztest((rep["mean"]*rep["count"]).round(), rep["count"])
print(f"Repeat-purchase rate after an on-time first order: {rep.loc[False,'mean']:.2%}")
print(f"Repeat-purchase rate after a late first order:     {rep.loc[True,'mean']:.2%}   (z-test p = {pz:.3f})")
print(f"Overall repeat rate is only {first.repeat.mean():.1%}: Olist is mostly a one-purchase marketplace.")
"""),
("md", """
## 5. Drivers of lateness: where to act
"""),
("code", """
L = fi.merge(fo[["order_id","is_late","is_delivered"]].rename(columns={"is_late":"late"}), on="order_id")
L = L[L.is_delivered].merge(ds[["seller_key","seller_state"]], on="seller_key").merge(dp[["product_key","category"]], on="product_key")
L["late"] = L.late.astype(bool)
L["dist_band"] = pd.cut(L.distance_km, [0,100,500,1000,2000,5000], labels=["<100","100-500","500-1k","1k-2k","2k+"])
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
b = L.groupby("dist_band", observed=True).late.mean()*100
axes[0].bar(b.index.astype(str), b.values, color=[TEAL, TEAL, GOLD, CORAL, CORAL])
axes[0].set_title("Late % by seller-to-customer distance (km)"); axes[0].set_ylabel("% late")
sel = L.groupby("seller_key").agg(items=("late","size"), late=("late","mean"))
sel = sel[sel["items"] >= 30].sort_values("late", ascending=False)
top = sel.head(int(len(sel)*0.1))
share = (top["items"]*top.late).sum()/(sel["items"]*sel.late).sum()
axes[1].hist(sel.late*100, bins=40, color=NAVY)
axes[1].axvline(top.late.min()*100, color=CORAL, ls="--")
axes[1].set_title(f"Worst 10% of sellers cause {share:.0%} of late items"); axes[1].set_xlabel("Seller late %"); axes[1].set_ylabel("Sellers")
style.save(fig, "04_drivers_distance_sellers"); plt.show()
print(f"{len(top)} sellers (worst 10% of those with 30+ items) account for {share:.0%} of all late items")
"""),
("md", """
## Conclusions
* Late delivery is the **single strongest driver of bad reviews**: a large effect, not just a significant one.
* The effect holds after controlling for order value, freight, size, distance, region and month.
* Lateness is concentrated in **long-distance routes**, a few **North/Northeast states**, and a **small set of sellers**.
  This makes it actionable (see the decision memo).
"""),
("code", """
import json
summary = dict(late_rate=float(d.is_late.mean()), review_ontime=float(ontime.mean()), review_late=float(late.mean()),
               bad_ontime=float(d[~d.is_late].bad_review.mean()), bad_late=float(d[d.is_late].bad_review.mean()),
               cohen_d=float(cohen_d), cramers_v=float(cramers_v), ols_late_coef=float(coef), logit_or=float(OR),
               repeat_ontime=float(rep.loc[False,'mean']), repeat_late=float(rep.loc[True,'mean']), repeat_p=float(pz),
               worst_sellers=int(len(top)), worst_sellers_share=float(share),
               delivered_reviewed=int(len(d)), gmv=float(fi.price.sum()), orders=int(len(fo)))
json.dump(summary, open("../reports/core_results.json","w"), indent=2); summary
"""),
]
build(NB, cells)

