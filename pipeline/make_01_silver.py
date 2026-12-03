from nbtools import build
import os
HERE = os.path.dirname(os.path.abspath(__file__))
NB = os.path.join(os.path.dirname(HERE), "notebooks", "01_bronze_to_silver.ipynb")

cells = [
("md", """
# 01 · Bronze ➜ Silver: Cleaning & Data-Quality Checks
**Olist End-to-End Analytics Project** · Irtaza Ahmed (03-168252-007)

**Goal:** take the 9 raw Olist CSVs (Bronze), fix types and known data problems, and save clean tables (Silver).
Every rule below is checked with **Great Expectations**, and the results are saved as evidence in `reports/dq_results.csv`.

| Layer | What it holds | Format |
|---|---|---|
| Bronze | Raw CSVs, untouched | CSV |
| **Silver** | Typed, de-duplicated, standardised | Parquet |
| Gold | Star schema for Power BI | Parquet |
"""),
("code", """
import pandas as pd, numpy as np, os, json, warnings
import great_expectations as gx
import great_expectations.expectations as gxe
warnings.filterwarnings("ignore")
BRONZE, SILVER, REPORTS = "../data/bronze", "../data/silver", "../reports"
os.makedirs(SILVER, exist_ok=True); os.makedirs(REPORTS, exist_ok=True)
pd.set_option("display.max_columns", 30)
print("Great Expectations", gx.__version__)
"""),
("md", "## 1. Load Bronze and profile every file"),
("code", """
files = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}
bronze = {k: pd.read_csv(os.path.join(BRONZE, v), dtype={"customer_zip_code_prefix": str, "seller_zip_code_prefix": str,
                                                         "geolocation_zip_code_prefix": str}) for k, v in files.items()}
profile = pd.DataFrame([{ "table": k, "rows": len(d), "columns": d.shape[1],
    "null_cells": int(d.isna().sum().sum()), "duplicate_rows": int(d.duplicated().sum()),
    "memory_MB": round(d.memory_usage(deep=True).sum()/1e6, 1)} for k, d in bronze.items()])
profile
"""),
("md", """
## 2. Data-quality findings (before cleaning)
These are the real problems found in the raw data. Each one gets a rule in the next section.
"""),
("code", """
o, r, p = bronze["orders"], bronze["reviews"], bronze["products"]
ts = ["order_purchase_timestamp","order_approved_at","order_delivered_carrier_date",
      "order_delivered_customer_date","order_estimated_delivery_date"]
for c in ts: o[c] = pd.to_datetime(o[c], errors="coerce")
findings = pd.DataFrame([
 ["orders", "Delivered orders with no delivery date", int(((o.order_status=="delivered") & o.order_delivered_customer_date.isna()).sum())],
 ["orders", "Delivered to customer before handed to carrier", int((o.order_delivered_customer_date < o.order_delivered_carrier_date).sum())],
 ["orders", "Approved before purchase", int((o.order_approved_at < o.order_purchase_timestamp).sum())],
 ["reviews", "Duplicate review_id", int(r.review_id.duplicated().sum())],
 ["reviews", "Orders with more than one review", int(r.order_id.duplicated().sum())],
 ["reviews", "Reviews with no comment text", int(r.review_comment_message.isna().sum())],
 ["products", "Products with no category", int(p.product_category_name.isna().sum())],
 ["products", "Misspelled columns ('lenght')", sum("lenght" in c for c in p.columns)],
 ["products", "Categories missing an English translation",
     int((~p.product_category_name.dropna().isin(bronze["category_translation"].product_category_name)).sum())],
 ["geolocation", "Duplicate rows (many points per zip)", int(bronze["geolocation"].duplicated().sum())],
 ["geolocation", "Points outside Brazil's bounding box", int((~bronze["geolocation"].geolocation_lat.between(-34,6) |
                                                                ~bronze["geolocation"].geolocation_lng.between(-74,-34)).sum())],
 ["payments", "Payments with value 0", int((bronze["payments"].payment_value == 0).sum())],
 ["order_items", "Items with price <= 0", int((bronze["order_items"].price <= 0).sum())],
], columns=["table","issue","rows_affected"])
findings.to_csv(f"{REPORTS}/dq_findings_raw.csv", index=False)
findings
"""),
("md", "## 3. Cleaning rules (Silver)"),
("code", """
STATE_REGION = {**dict.fromkeys(["AC","AP","AM","PA","RO","RR","TO"], "North"),
                **dict.fromkeys(["AL","BA","CE","MA","PB","PE","PI","RN","SE"], "Northeast"),
                **dict.fromkeys(["DF","GO","MT","MS"], "Center-West"),
                **dict.fromkeys(["ES","MG","RJ","SP"], "Southeast"),
                **dict.fromkeys(["PR","RS","SC"], "South")}

def clean_text(s): return s.astype("string").str.strip().str.lower()

# --- orders
orders = o.copy()
orders["order_status"] = clean_text(orders.order_status)
# a delivery can't happen before the parcel reaches the carrier -> treat carrier date as unreliable
bad_carrier = orders.order_delivered_customer_date < orders.order_delivered_carrier_date
orders.loc[bad_carrier, "order_delivered_carrier_date"] = pd.NaT
orders["is_delivered"] = (orders.order_status == "delivered") & orders.order_delivered_customer_date.notna()
orders["delivery_days"] = (orders.order_delivered_customer_date - orders.order_purchase_timestamp).dt.total_seconds()/86400
orders["delay_days"] = (orders.order_delivered_customer_date.dt.normalize() - orders.order_estimated_delivery_date).dt.days
orders["is_late"] = orders.is_delivered & (orders.delay_days > 0)
orders["promised_days"] = (orders.order_estimated_delivery_date - orders.order_purchase_timestamp).dt.days

# --- customers & sellers
customers = bronze["customers"].copy()
customers["customer_city"] = clean_text(customers.customer_city)
customers["customer_state"] = customers.customer_state.str.upper().str.strip()
customers["customer_region"] = customers.customer_state.map(STATE_REGION)
sellers = bronze["sellers"].copy()
sellers["seller_city"] = clean_text(sellers.seller_city)
sellers["seller_state"] = sellers.seller_state.str.upper().str.strip()
sellers["seller_region"] = sellers.seller_state.map(STATE_REGION)

# --- products: fix typos, translate, fill unknown category
products = p.rename(columns={"product_name_lenght": "product_name_length",
                             "product_description_lenght": "product_description_length"})
tr = bronze["category_translation"]
products = products.merge(tr, on="product_category_name", how="left")
products["product_category_name_english"] = (products.product_category_name_english
    .fillna(products.product_category_name).fillna("unknown"))
products["product_category_name"] = products.product_category_name.fillna("desconhecido")
products["product_volume_cm3"] = products.product_length_cm * products.product_height_cm * products.product_width_cm

# --- reviews: one review per order (keep the most recent answer)
reviews = r.copy()
for c in ["review_creation_date","review_answer_timestamp"]: reviews[c] = pd.to_datetime(reviews[c])
reviews = (reviews.sort_values("review_answer_timestamp")
                  .drop_duplicates("order_id", keep="last"))
reviews["has_comment"] = reviews.review_comment_message.notna()

# --- items & payments
items = bronze["order_items"].copy()
items["shipping_limit_date"] = pd.to_datetime(items.shipping_limit_date)
payments = bronze["payments"].copy()
payments["payment_type"] = clean_text(payments.payment_type)

# --- geolocation: one point per zip prefix (median), only points inside Brazil
g = bronze["geolocation"]
g = g[g.geolocation_lat.between(-34, 6) & g.geolocation_lng.between(-74, -34)]
geolocation = (g.groupby("geolocation_zip_code_prefix", as_index=False)
                .agg(lat=("geolocation_lat","median"), lng=("geolocation_lng","median"),
                     city=("geolocation_city","first"), state=("geolocation_state","first")))

silver = dict(orders=orders, customers=customers, sellers=sellers, products=products, reviews=reviews,
              order_items=items, payments=payments, geolocation=geolocation, category_translation=tr)
pd.DataFrame([{"table": k, "bronze_rows": len(bronze.get(k, v)), "silver_rows": len(v)} for k, v in silver.items()])
"""),
("md", """
## 4. Great Expectations suite
Each Silver table is validated against a suite of expectations. A failed check stops the pipeline.
"""),
("code", """
ctx = gx.get_context(mode="ephemeral")
ds = ctx.data_sources.add_pandas("silver")

def validate(name, df, exps):
    suite = ctx.suites.add(gx.ExpectationSuite(name=f"{name}_suite"))
    for e in exps: suite.add_expectation(e)
    batch = ds.add_dataframe_asset(name).add_batch_definition_whole_dataframe("all").get_batch(
        batch_parameters={"dataframe": df})
    res = batch.validate(suite)
    return [{"table": name, "expectation": x.expectation_config.type,
             "column": x.expectation_config.kwargs.get("column", x.expectation_config.kwargs.get("column_list", "")),
             "success": x.success,
             "unexpected": x.result.get("unexpected_count", x.result.get("observed_value"))} for x in res.results]

R = []
R += validate("orders", orders, [
    gxe.ExpectColumnValuesToBeUnique(column="order_id"),
    gxe.ExpectColumnValuesToNotBeNull(column="customer_id"),
    gxe.ExpectColumnValuesToBeInSet(column="order_status", value_set=["delivered","shipped","canceled","unavailable",
                                                                    "invoiced","processing","created","approved"]),
    gxe.ExpectColumnValuesToNotBeNull(column="order_purchase_timestamp"),
    gxe.ExpectColumnValuesToBeBetween(column="delivery_days", min_value=0, max_value=250),
])
R += validate("customers", customers, [
    gxe.ExpectColumnValuesToBeUnique(column="customer_id"),
    gxe.ExpectColumnValuesToNotBeNull(column="customer_region"),
    gxe.ExpectColumnValueLengthsToEqual(column="customer_state", value=2),
])
R += validate("sellers", sellers, [
    gxe.ExpectColumnValuesToBeUnique(column="seller_id"),
    gxe.ExpectColumnValuesToNotBeNull(column="seller_region"),
])
R += validate("products", products, [
    gxe.ExpectColumnValuesToBeUnique(column="product_id"),
    gxe.ExpectColumnValuesToNotBeNull(column="product_category_name_english"),
    gxe.ExpectColumnValuesToBeBetween(column="product_weight_g", min_value=0, max_value=50000),
])
R += validate("order_items", items, [
    gxe.ExpectCompoundColumnsToBeUnique(column_list=["order_id","order_item_id"]),
    gxe.ExpectColumnValuesToBeBetween(column="price", min_value=0.01),
    gxe.ExpectColumnValuesToBeBetween(column="freight_value", min_value=0),
    gxe.ExpectColumnValuesToBeInSet(column="seller_id", value_set=sellers.seller_id.tolist()),
    gxe.ExpectColumnValuesToBeInSet(column="product_id", value_set=products.product_id.tolist()),
])
R += validate("reviews", reviews, [
    gxe.ExpectColumnValuesToBeUnique(column="order_id"),
    gxe.ExpectColumnValuesToBeBetween(column="review_score", min_value=1, max_value=5),
])
R += validate("payments", payments, [
    gxe.ExpectColumnValuesToBeInSet(column="payment_type", value_set=["credit_card","boleto","voucher","debit_card","not_defined"]),
    gxe.ExpectColumnValuesToBeBetween(column="payment_value", min_value=0),
])
dq = pd.DataFrame(R); dq.to_csv(f"{REPORTS}/dq_results.csv", index=False)
print(f"{dq.success.sum()} / {len(dq)} expectations passed")
dq
"""),
("code", """
assert dq.success.all(), "Data-quality gate failed - see table above"
for k, v in silver.items():
    v.to_parquet(f"{SILVER}/{k}.parquet", index=False)
print("Silver layer written:", sorted(os.listdir(SILVER)))
"""),
("md", """
### Summary
* All **9 files** loaded; problems found are listed in `reports/dq_findings_raw.csv`.
* Fixes: typed timestamps, removed duplicate reviews (one per order), fixed the `lenght` typos, translated categories
  (unknown ➜ `unknown`), dropped geolocation points outside Brazil and reduced 1M points to one per zip,
  added `customer_region` / `seller_region` (used for **row-level security** in Power BI).
* New features: `delivery_days`, `delay_days`, `is_late`, `promised_days`, `product_volume_cm3`.
* Every Silver table passed its Great Expectations suite ➜ `reports/dq_results.csv`.
"""),
]
build(NB, cells)
