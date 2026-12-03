from nbtools import build
import os
HERE = os.path.dirname(os.path.abspath(__file__))
NB = os.path.join(os.path.dirname(HERE), "notebooks", "02_silver_to_gold_star_schema.ipynb")

cells = [
("md", """
# 02 · Silver ➜ Gold: Star Schema
Builds the dimensional model that the Power BI semantic layer reads.

```
                 dim_date
                    │
 dim_customer ── fact_orders ──┐
       │                       │ (order_id)
       └──── fact_order_items ─┴── dim_product
                    │
                dim_seller
```
* **Two facts at two grains:** `fact_orders` (one row per order: delivery, review, payment) and
  `fact_order_items` (one row per item: price, freight, seller, product).
* **Integer surrogate keys** replace the 32-character text IDs, which makes the model much smaller (see the optimization step).
* `customer_region` on `dim_customer` drives **row-level security**.
"""),
("code", """
import pandas as pd, numpy as np, os
SILVER, GOLD = "../data/silver", "../data/gold"
os.makedirs(GOLD, exist_ok=True)
S = {f[:-8]: pd.read_parquet(f"{SILVER}/{f}") for f in os.listdir(SILVER) if f.endswith(".parquet")}
{k: len(v) for k, v in S.items()}
"""),
("md", "## 1. Dimensions"),
("code", """
geo = S["geolocation"].set_index("geolocation_zip_code_prefix")[["lat","lng"]]

def add_key(df, name):
    df = df.reset_index(drop=True); df.insert(0, name, np.arange(1, len(df)+1, dtype="int32")); return df

dim_customer = S["customers"].merge(geo, left_on="customer_zip_code_prefix", right_index=True, how="left")
dim_customer = add_key(dim_customer.rename(columns={"customer_zip_code_prefix": "customer_zip"}), "customer_key")

dim_seller = S["sellers"].merge(geo, left_on="seller_zip_code_prefix", right_index=True, how="left")
dim_seller = add_key(dim_seller.rename(columns={"seller_zip_code_prefix": "seller_zip"}), "seller_key")

dim_product = add_key(S["products"][["product_id","product_category_name","product_category_name_english",
    "product_photos_qty","product_weight_g","product_volume_cm3","product_description_length"]], "product_key")
dim_product = dim_product.rename(columns={"product_category_name_english": "category", "product_category_name": "category_pt"})
dim_product["category"] = dim_product.category.str.replace("_", " ").str.title()

dates = pd.date_range("2016-09-01", "2018-12-31", freq="D")
dim_date = pd.DataFrame({"date": dates})
dim_date["date_key"] = dim_date.date.dt.strftime("%Y%m%d").astype("int32")
dim_date["year"] = dim_date.date.dt.year.astype("int16")
dim_date["quarter"] = "Q" + dim_date.date.dt.quarter.astype(str)
dim_date["month_no"] = dim_date.date.dt.month.astype("int8")
dim_date["month"] = dim_date.date.dt.strftime("%b")
dim_date["year_month"] = dim_date.date.dt.strftime("%Y-%m")
dim_date["year_month_key"] = (dim_date.year.astype(int)*100 + dim_date.month_no).astype("int32")
dim_date["weekday"] = dim_date.date.dt.strftime("%a")
dim_date["weekday_no"] = dim_date.date.dt.dayofweek.astype("int8")
dim_date["is_weekend"] = dim_date.weekday_no >= 5
dim_date = dim_date[["date_key","date","year","quarter","month_no","month","year_month","year_month_key","weekday","weekday_no","is_weekend"]]
for n, d in [("dim_customer", dim_customer), ("dim_seller", dim_seller), ("dim_product", dim_product), ("dim_date", dim_date)]:
    print(f"{n:14s} {len(d):>7,} rows  {d.shape[1]} cols")
"""),
("md", "## 2. Facts"),
("code", """
o, it, pay, rev = S["orders"], S["order_items"], S["payments"], S["reviews"]
ck = dim_customer.set_index("customer_id").customer_key
sk = dim_seller.set_index("seller_id").seller_key
pk = dim_product.set_index("product_id").product_key

pay_o = pay.groupby("order_id").agg(payment_value=("payment_value","sum"),
        payment_installments=("payment_installments","max"),
        payment_type=("payment_type", lambda s: s.value_counts().index[0]))
it_o = it.groupby("order_id").agg(items_count=("order_item_id","count"), item_value=("price","sum"),
        freight_value=("freight_value","sum"), sellers_count=("seller_id","nunique"))
rv = rev.set_index("order_id")[["review_score","has_comment"]]

f = (o.merge(pay_o, on="order_id", how="left").merge(it_o, on="order_id", how="left")
      .merge(rv, on="order_id", how="left"))
fact_orders = pd.DataFrame({
    "order_id": f.order_id,
    "customer_key": f.customer_id.map(ck).astype("int32"),
    "purchase_date_key": f.order_purchase_timestamp.dt.strftime("%Y%m%d").astype("int32"),
    "delivered_date_key": f.order_delivered_customer_date.dt.strftime("%Y%m%d").fillna("0").astype("int32").replace(0, pd.NA).astype("Int32"),
    "order_status": f.order_status,
    "payment_type": f.payment_type,
    "payment_installments": f.payment_installments.astype("Int16"),
    "items_count": f.items_count.fillna(0).astype("int16"),
    "sellers_count": f.sellers_count.fillna(0).astype("int16"),
    "item_value": f.item_value.round(2),
    "freight_value": f.freight_value.round(2),
    "payment_value": f.payment_value.round(2),
    "is_delivered": f.is_delivered,
    "is_late": f.is_late,
    "delivery_days": f.delivery_days.round(2),
    "delay_days": f.delay_days.astype("Int16"),
    "promised_days": f.promised_days.astype("Int16"),
    "review_score": f.review_score.astype("Int8"),
    "has_comment": f.has_comment,
})
fact_orders["is_late"] = fact_orders.is_late.where(fact_orders.is_delivered)   # null when not delivered

oi = it.merge(o[["order_id","customer_id","order_purchase_timestamp"]], on="order_id")
oi = oi.merge(fact_orders[["order_id","is_late","delivery_days","review_score"]], on="order_id", how="left")
fact_order_items = pd.DataFrame({
    "order_id": oi.order_id,
    "order_item_id": oi.order_item_id.astype("int16"),
    "customer_key": oi.customer_id.map(ck).astype("int32"),
    "seller_key": oi.seller_id.map(sk).astype("int32"),
    "product_key": oi.product_id.map(pk).astype("int32"),
    "purchase_date_key": oi.order_purchase_timestamp.dt.strftime("%Y%m%d").astype("int32"),
    "price": oi.price.round(2),
    "freight_value": oi.freight_value.round(2),
    "is_late": oi.is_late,
    "review_score": oi.review_score,
})
# seller -> customer distance (km): a key driver of delivery time
c_ll = dim_customer.set_index("customer_key")[["lat","lng"]]
s_ll = dim_seller.set_index("seller_key")[["lat","lng"]]
a = c_ll.reindex(fact_order_items.customer_key).to_numpy(); b = s_ll.reindex(fact_order_items.seller_key).to_numpy()
la1, lo1, la2, lo2 = map(np.radians, [a[:,0], a[:,1], b[:,0], b[:,1]])
h = np.sin((la2-la1)/2)**2 + np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
fact_order_items["distance_km"] = np.round(6371*2*np.arcsin(np.sqrt(h)), 1)
print(f"fact_orders      {len(fact_orders):>7,} rows")
print(f"fact_order_items {len(fact_order_items):>7,} rows")
"""),
("md", """
## 2b. Report-ready attributes
These labels are computed here in the Gold layer rather than in Power Query. Pushing transformations upstream keeps the semantic model a thin, fast load. This follows the Best Practice Analyzer rule *Minimize Power Query transformations*.
"""),
("code", """
fo = fact_orders
deliv = fo.is_delivered.fillna(False).astype(bool).to_numpy(); late = fo.is_late.fillna(False).astype(bool).to_numpy()
fo["delivery_status"] = np.select([~deliv, late], ["Not delivered", "Late"], "On time")
d = fo.delay_days.astype(float)
fo["delay_bucket"] = np.select(
    [d.isna(), d <= -15, d <= -8, d <= -1, d == 0, d <= 3, d <= 7, d <= 14],
    [None, "1. 15+ days early", "2. 8-14 early", "3. 1-7 early", "4. On the day", "5. 1-3 late", "6. 4-7 late", "7. 8-14 late"],
    "8. 15+ late")
fo["delay_bucket"] = fo["delay_bucket"].where(d.notna(), None)
x = fact_order_items.distance_km.astype(float)
fact_order_items["distance_band"] = np.select(
    [x.isna(), x < 100, x < 500, x < 1000, x < 2000],
    ["Unknown", "1. <100 km", "2. 100-500 km", "3. 500-1,000 km", "4. 1,000-2,000 km"], "5. 2,000+ km")
dim_seller["seller"] = "Seller " + dim_seller.seller_key.astype(str).str.zfill(4)
# integer surrogate for the person behind the customer (VertiPaq showed the GUID text was 15% of the model)
dim_customer["customer_unique_key"] = (pd.factorize(dim_customer.customer_unique_id)[0] + 1).astype("int32")
for c in ["review_score", "delay_days", "promised_days", "payment_installments"]:
    if c in fo: fo[c] = fo[c].astype("Int64")
fact_order_items["review_score"] = fact_order_items["review_score"].astype("Int64")
pd.concat([fo.delivery_status.value_counts(), fact_order_items.distance_band.value_counts()])
"""),
("md", "## 3. Integrity checks (every foreign key must find its dimension)"),
("code", """
checks = {
 "items.customer_key in dim_customer": fact_order_items.customer_key.isin(dim_customer.customer_key).all(),
 "items.seller_key in dim_seller": fact_order_items.seller_key.isin(dim_seller.seller_key).all(),
 "items.product_key in dim_product": fact_order_items.product_key.isin(dim_product.product_key).all(),
 "orders.purchase_date_key in dim_date": fact_orders.purchase_date_key.isin(dim_date.date_key).all(),
 "orders.order_id unique": fact_orders.order_id.is_unique,
 "item revenue = order item_value": abs(fact_order_items.price.sum() - fact_orders.item_value.sum()) < 1,
}
for k, v in checks.items(): print(("PASS " if v else "FAIL ") + k)
assert all(checks.values())
"""),
("code", """
gold = dict(dim_customer=dim_customer.drop(columns=["customer_id"]), dim_seller=dim_seller, dim_product=dim_product,
            dim_date=dim_date, fact_orders=fact_orders, fact_order_items=fact_order_items)
# keep customer_id for traceability in a mapping table (not loaded into Power BI)
dim_customer[["customer_key","customer_id"]].to_parquet(f"{GOLD}/map_customer_id.parquet", index=False)
for k, v in gold.items(): v.to_parquet(f"{GOLD}/{k}.parquet", index=False)
pd.DataFrame([{"table": k, "rows": len(v), "columns": v.shape[1],
               "size_KB": round(os.path.getsize(f"{GOLD}/{k}.parquet")/1024)} for k, v in gold.items()])
"""),
("md", """
### Headline numbers from the Gold layer
"""),
("code", """
d = fact_orders[fact_orders.is_delivered]
print(f"Orders: {len(fact_orders):,} | Delivered: {len(d):,} | GMV: R$ {fact_order_items.price.sum():,.0f}")
print(f"Late deliveries: {d.is_late.mean():.1%} | Avg review on-time: {d[~d.is_late.astype(bool)].review_score.mean():.2f} "
      f"vs late: {d[d.is_late.astype(bool)].review_score.mean():.2f}")
"""),
]
build(NB, cells)
