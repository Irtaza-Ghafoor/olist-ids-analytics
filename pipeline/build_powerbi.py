"""Generates the Olist Power BI Project (PBIP).

  python build_powerbi.py            -> optimized star-schema model  (PowerBI/Olist Analytics.pbip)
  python build_powerbi.py --before   -> naive first-draft model      (PowerBI_before/Olist Before.pbip)
"""
import json, os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = ROOT.replace("\\", "/")
BEFORE = "--before" in sys.argv
NAME = "Olist Before" if BEFORE else "Olist Analytics"
OUT = os.path.join(ROOT, "PowerBI_before" if BEFORE else "PowerBI")
SM, RP = os.path.join(OUT, f"{NAME}.SemanticModel"), os.path.join(OUT, f"{NAME}.Report")
R = json.load(open(os.path.join(ROOT, "reports", "track4_results.json")))
ATT_BAD = round(R["causal"]["att_bad"], 4)


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), indent=2)


CUR, PCT, INT, DEC1, DEC2 = 'R$ #,0', '0.0%', '#,0', '0.0', '0.00'


def col(name, dtype, fmt=None, hidden=False, sort=None, summarize="none", cat=None, src=None):
    c = {"name": name, "dataType": dtype, "sourceColumn": src or name, "summarizeBy": summarize}
    if fmt: c["formatString"] = fmt
    if hidden: c["isHidden"] = True
    if sort: c["sortByColumn"] = sort
    if cat: c["dataCategory"] = cat
    return c


def mtable(name, cols, m, hidden=False, measures=None, extra=None):
    t = {"name": name, "columns": cols,
         "partitions": [{"name": name, "mode": "import", "source": {"type": "m", "expression": m.strip().split("\n")}}]}
    if hidden: t["isHidden"] = True
    if measures: t["measures"] = measures
    if extra: t.update(extra)
    return t


def pq(file, keep=None, steps=""):
    sel = f'\n    Kept = Table.SelectColumns(Src, {{{", ".join(json.dumps(k) for k in keep)}}}),' if keep else "\n    Kept = Src,"
    return f'''
let
    Src = Parquet.Document(File.Contents("{P}/data/gold/{file}.parquet")),{sel}{steps}
    Result = {"Final" if steps else "Kept"}
in
    Result
'''


def csv(file):
    return f'''
let
    Src = Csv.Document(File.Contents("{P}/data/bronze/{file}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Result = Table.PromoteHeaders(Src, [PromoteAllScalars=true])
in
    Result
'''


def ms(name, expr, fmt, folder, desc=""):
    d = {"name": name, "expression": expr.strip().split("\n"), "formatString": fmt, "displayFolder": folder}
    if not desc and folder != "m":          # optimized model: every measure documented (BPA rule)
        desc = f"{name}: {folder.split(' ', 1)[-1]} measure. Logic: {' '.join(expr.split())[:180]}"
    if desc: d["description"] = desc
    return d


# ======================================================================= MEASURES
F, I = "fact_orders", "fact_order_items"
measures = [
    ms("GMV", f"SUM ( {I}[price] )", CUR, "1 Sales", "Gross merchandise value: sum of item prices (excl. freight)."),
    ms("Freight", f"SUM ( {I}[freight_value] )", CUR, "1 Sales"),
    ms("Orders", f"COUNTROWS ( {F} )", INT, "1 Sales"),
    ms("Items Sold", f"COUNTROWS ( {I} )", INT, "1 Sales"),
    ms("AOV", f"DIVIDE ( SUM ( {F}[payment_value] ), [Orders] )", CUR, "1 Sales", "Average order value (payment incl. freight)."),
    ms("Customers", f"CALCULATE ( DISTINCTCOUNT ( dim_customer[customer_unique_id] ), {F} )", INT, "1 Sales"),
    ms("Repeat Customer %", f"""VAR t =
    ADDCOLUMNS (
        CALCULATETABLE ( VALUES ( dim_customer[customer_unique_id] ), {F} ),
        "@n", CALCULATE ( COUNTROWS ( {F} ) )
    )
RETURN
    DIVIDE ( COUNTROWS ( FILTER ( t, [@n] > 1 ) ), COUNTROWS ( t ) )""", PCT, "1 Sales", "Share of customers with 2+ orders."),
    ms("GMV PY", f"CALCULATE ( [GMV], SAMEPERIODLASTYEAR ( dim_date[date] ) )", CUR, "1 Sales"),
    ms("GMV YoY %", "IF ( NOT ISBLANK ( [GMV PY] ), DIVIDE ( [GMV] - [GMV PY], [GMV PY] ) )", PCT, "1 Sales"),
    ms("Freight % of GMV", "DIVIDE ( [Freight], [GMV] )", PCT, "1 Sales"),
    # delivery
    ms("Delivered Orders", f"CALCULATE ( [Orders], {F}[is_delivered] = TRUE () )", INT, "2 Delivery"),
    ms("Late Orders", f"CALCULATE ( [Orders], {F}[is_late] = TRUE () )", INT, "2 Delivery"),
    ms("Late Rate %", "DIVIDE ( [Late Orders], [Delivered Orders] )", PCT, "2 Delivery", "Delivered after the promised date."),
    ms("On-Time %", "1 - [Late Rate %]", PCT, "2 Delivery", "OTIF proxy: delivered on or before the promised date."),
    ms("Avg Delivery Days", f"CALCULATE ( AVERAGE ( {F}[delivery_days] ), {F}[is_delivered] = TRUE () )", DEC1, "2 Delivery"),
    ms("Avg Promised Days", f"AVERAGE ( {F}[promised_days] )", DEC1, "2 Delivery"),
    ms("Avg Days Late (late orders)", f"CALCULATE ( AVERAGE ( {F}[delay_days] ), {F}[is_late] = TRUE () )", DEC1, "2 Delivery"),
    ms("Item Late Rate %", f"""DIVIDE (
    CALCULATE ( COUNTROWS ( {I} ), {I}[is_late] = TRUE () ),
    CALCULATE ( COUNTROWS ( {I} ), NOT ISBLANK ( {I}[is_late] ) )
)""", PCT, "2 Delivery", "Late rate at item level, for seller / product / route analysis."),
    ms("Avg Distance km", f"AVERAGE ( {I}[distance_km] )", INT, "2 Delivery"),
    # reviews
    ms("Avg Review", f"AVERAGE ( {F}[review_score] )", DEC2, "3 Reviews"),
    ms("Avg Review On-Time", f"CALCULATE ( [Avg Review], {F}[is_late] = FALSE (), {F}[is_delivered] = TRUE () )", DEC2, "3 Reviews"),
    ms("Avg Review Late", f"CALCULATE ( [Avg Review], {F}[is_late] = TRUE () )", DEC2, "3 Reviews"),
    ms("Review Gap (On-Time - Late)", "[Avg Review On-Time] - [Avg Review Late]", DEC2, "3 Reviews"),
    ms("Reviews", f"CALCULATE ( [Orders], NOT ISBLANK ( {F}[review_score] ) )", INT, "3 Reviews"),
    ms("Bad Reviews", f"CALCULATE ( [Orders], {F}[review_score] <= 2 )", INT, "3 Reviews", "1-2 star reviews."),
    ms("Bad Review %", "DIVIDE ( [Bad Reviews], [Reviews] )", PCT, "3 Reviews"),
    ms("Item Avg Review", f"AVERAGE ( {I}[review_score] )", DEC2, "3 Reviews"),
    ms("NPS Proxy", f"""VAR promoters = CALCULATE ( [Orders], {F}[review_score] = 5 )
VAR detractors = CALCULATE ( [Orders], {F}[review_score] <= 3 )
RETURN
    DIVIDE ( promoters - detractors, [Reviews] ) * 100""", "0", "3 Reviews", "5 stars = promoter, 1-3 = detractor. Range -100..100."),
    ms("Bad Reviews from Late", f"CALCULATE ( [Bad Reviews], {F}[is_late] = TRUE () )", INT, "3 Reviews"),
    # causal / what-if
    ms("Causal Effect (ATT)", f"{ATT_BAD}", PCT, "4 Impact",
       "Propensity-score-matched effect of lateness on P(1-2 star review) from notebook 04."),
    ms("Late Reduction Target", "SELECTEDVALUE ( 'Late Reduction %'[Late Reduction %], 0.25 )", PCT, "4 Impact"),
    ms("Late Orders Avoided", "[Late Orders] * [Late Reduction Target]", INT, "4 Impact"),
    ms("Bad Reviews Avoided", "[Late Orders Avoided] * [Causal Effect (ATT)]", INT, "4 Impact",
       "Bad reviews removed if late deliveries fall by the selected %. Uses the causal estimate, not the raw gap."),
    ms("Projected Bad Review %", "DIVIDE ( [Bad Reviews] - [Bad Reviews Avoided], [Reviews] )", PCT, "4 Impact"),
    ms("Projected Avg Review", f"[Avg Review] + DIVIDE ( [Late Orders Avoided], [Reviews] ) * {abs(round(R['causal']['att_review'], 3))}",
       DEC2, "4 Impact"),
    ms("Headline", f"""VAR gap = FORMAT ( [Review Gap (On-Time - Late)], "0.0" )
RETURN
    FORMAT ( [Late Rate %], "0.0%" ) & " of orders arrive late, and those orders score " & gap
        & " stars lower. Late orders are " & FORMAT ( DIVIDE ( [Bad Reviews from Late], [Bad Reviews] ), "0%" )
        & " of all 1-2 star reviews." """, "", "5 Labels"),
    ms("Late Rate % (trend)", "IF ( [Delivered Orders] >= 300, [Late Rate %] )", PCT, "6 Chart helpers",
       "Hides months with too few orders (Sep-Dec 2016) so the trend line isn't distorted."),
    ms("Avg Delivery Days (trend)", "IF ( [Delivered Orders] >= 300, [Avg Delivery Days] )", DEC1, "6 Chart helpers"),
    ms("Avg Promised Days (trend)", "IF ( [Delivered Orders] >= 300, [Avg Promised Days] )", DEC1, "6 Chart helpers"),
    ms("Avg Review (delivered)", f"CALCULATE ( [Avg Review], {F}[is_delivered] = TRUE () )", DEC2, "6 Chart helpers"),
    ms("Item Late Rate % (known distance)", f"CALCULATE ( [Item Late Rate %], NOT ISBLANK ( {I}[distance_km] ) )", PCT, "6 Chart helpers"),
    ms("Seller Late Rate % (30+ items)", "IF ( [Items Sold] >= 30, [Item Late Rate %] )", PCT, "6 Chart helpers"),
    ms("Seller Avg Review (30+ items)", "IF ( [Items Sold] >= 30, [Item Avg Review] )", DEC2, "6 Chart helpers"),
    ms("Data Note", f"\"Orders: \" & FORMAT ( [Orders], \"#,0\" ) & \"  |  Sep 2016 - Oct 2018\"", "", "5 Labels"),
]

# ======================================================================= TABLES
fo_steps = """
    Status = Table.AddColumn(Kept, "delivery_status", each if [is_delivered] <> true then "Not delivered"
                 else if [is_late] = true then "Late" else "On time", type text),
    Bucket = Table.AddColumn(Status, "delay_bucket", each
        let x = [delay_days] in
        if x = null then null else if x <= -15 then "1. 15+ days early" else if x <= -8 then "2. 8-14 early"
        else if x <= -1 then "3. 1-7 early" else if x = 0 then "4. On the day" else if x <= 3 then "5. 1-3 late"
        else if x <= 7 then "6. 4-7 late" else if x <= 14 then "7. 8-14 late" else "8. 15+ late", type text),
    Final = Table.TransformColumnTypes(Bucket, {{"review_score", Int64.Type}, {"delay_days", Int64.Type},
                 {"promised_days", Int64.Type}, {"payment_installments", Int64.Type}, {"delivered_date_key", Int64.Type}}),"""
fi_steps = """
    Band = Table.AddColumn(Kept, "distance_band", each
        let x = [distance_km] in if x = null then "Unknown" else if x < 100 then "1. <100 km"
        else if x < 500 then "2. 100-500 km" else if x < 1000 then "3. 500-1,000 km"
        else if x < 2000 then "4. 1,000-2,000 km" else "5. 2,000+ km", type text),
    Final = Table.TransformColumnTypes(Band, {{"review_score", Int64.Type}}),"""
ds_steps = """
    Label = Table.AddColumn(Kept, "seller", each "Seller " & Text.PadStart(Text.From([seller_key]), 4, "0"), type text),
    Final = Label,"""

def opt_tables():
    return [
        mtable("_Measures", [col("x", "string", hidden=True)], 'let Src = #table(type table [x = text], {}) in Src', measures=measures),
        mtable(F, [
            col("customer_key", "int64", hidden=True), col("purchase_date_key", "int64", hidden=True),
            col("order_status", "string"), col("payment_type", "string"), col("payment_installments", "int64", INT),
            col("items_count", "int64", INT), col("item_value", "double", CUR), col("freight_value", "double", CUR),
            col("payment_value", "double", CUR), col("is_delivered", "boolean"), col("is_late", "boolean"),
            col("delivery_days", "double", DEC1), col("delay_days", "int64", INT), col("promised_days", "int64", INT),
            col("review_score", "int64", "0"), col("delivery_status", "string"), col("delay_bucket", "string"),
        ], pq(F, ["customer_key","purchase_date_key","order_status","payment_type","payment_installments","items_count",
                  "item_value","freight_value","payment_value","is_delivered","is_late","delivery_days","delay_days",
                  "promised_days","review_score","delivered_date_key"], fo_steps).replace(
                  ', {"delivered_date_key", Int64.Type}', "").replace(', "delivered_date_key"', "")),
        mtable(I, [
            col("customer_key", "int64", hidden=True), col("seller_key", "int64", hidden=True),
            col("product_key", "int64", hidden=True), col("purchase_date_key", "int64", hidden=True),
            col("price", "double", CUR), col("freight_value", "double", CUR), col("is_late", "boolean"),
            col("review_score", "int64", "0"), col("distance_km", "double", INT), col("distance_band", "string"),
        ], pq(I, ["customer_key","seller_key","product_key","purchase_date_key","price","freight_value","is_late",
                  "review_score","distance_km"], fi_steps)),
        mtable("dim_customer", [
            col("customer_key", "int64", hidden=True), col("customer_unique_id", "string", hidden=True),
            col("customer_city", "string", cat="City"), col("customer_state", "string", cat="StateOrProvince"),
            col("customer_region", "string"),
        ], pq("dim_customer", ["customer_key","customer_unique_id","customer_city","customer_state","customer_region"]),
           extra={"hierarchies": [{"name": "Geography", "levels": [
               {"name": "Region", "ordinal": 0, "column": "customer_region"},
               {"name": "State", "ordinal": 1, "column": "customer_state"},
               {"name": "City", "ordinal": 2, "column": "customer_city"}]}]}),
        mtable("dim_seller", [
            col("seller_key", "int64", hidden=True), col("seller", "string"), col("seller_city", "string", cat="City"),
            col("seller_state", "string", cat="StateOrProvince"), col("seller_region", "string"),
        ], pq("dim_seller", ["seller_key","seller_city","seller_state","seller_region"], ds_steps)),
        mtable("dim_product", [
            col("product_key", "int64", hidden=True), col("category", "string"),
            col("product_weight_g", "double", INT), col("product_photos_qty", "double", "0"),
        ], pq("dim_product", ["product_key","category","product_weight_g","product_photos_qty"])),
        mtable("dim_date", [
            col("date_key", "int64", hidden=True), col("date", "dateTime", "dd mmm yyyy"), col("year", "int64", "0"),
            col("quarter", "string"), col("month_no", "int64", hidden=True), col("month", "string", sort="month_no"),
            col("year_month_key", "int64", hidden=True), col("year_month", "string", sort="year_month_key"),
            col("weekday_no", "int64", hidden=True), col("weekday", "string", sort="weekday_no"), col("is_weekend", "boolean"),
        ], pq("dim_date", None, """
    Final = Table.TransformColumnTypes(Kept, {{"date", type date}, {"year", Int64.Type}, {"month_no", Int64.Type},
                {"weekday_no", Int64.Type}, {"date_key", Int64.Type}, {"year_month_key", Int64.Type}}),"""),
           extra={"dataCategory": "Time"}),
        mtable("Late Reduction %", [col("Late Reduction %", "double", "0%")], """
let
    Src = Table.FromList({0, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75}, Splitter.SplitByNothing(), {"Late Reduction %"}),
    Result = Table.TransformColumnTypes(Src, {{"Late Reduction %", type number}})
in
    Result"""),
        mtable("security_user_region", [col("email", "string"), col("region", "string")], """
let
    Src = #table(type table [email = text, region = text], {
        {"manager.north@olist-demo.com", "North"}, {"manager.northeast@olist-demo.com", "Northeast"},
        {"manager.centerwest@olist-demo.com", "Center-West"}, {"manager.southeast@olist-demo.com", "Southeast"},
        {"manager.south@olist-demo.com", "South"}})
in
    Src""", hidden=True),
    ]

rels = [
    (F, "customer_key", "dim_customer", "customer_key"), (F, "purchase_date_key", "dim_date", "date_key"),
    (I, "customer_key", "dim_customer", "customer_key"), (I, "seller_key", "dim_seller", "seller_key"),
    (I, "product_key", "dim_product", "product_key"), (I, "purchase_date_key", "dim_date", "date_key"),
]
REGIONS = ["North", "Northeast", "Center-West", "Southeast", "South"]
roles = [{"name": f"Region - {r}", "modelPermission": "read",
          "tablePermissions": [{"name": "dim_customer", "filterExpression": f'[customer_region] = "{r}"'}]} for r in REGIONS]
roles.append({"name": "Regional Manager (dynamic)", "modelPermission": "read", "tablePermissions": [
    {"name": "dim_customer", "filterExpression":
     "[customer_region] IN CALCULATETABLE ( VALUES ( security_user_region[region] ), security_user_region[email] = USERPRINCIPALNAME () )"},
    {"name": "security_user_region", "filterExpression": "FALSE ()"}]})


# ---------------- naive "before" model: raw files, text GUID keys, every column, auto date/time, bi-directional
def before_tables():
    def raw(name, file, cols, types):
        tps = ", ".join(f'{{"{c}", {t}}}' for c, t in types.items())
        m = csv(file).replace("    Result = Table.PromoteHeaders(Src, [PromoteAllScalars=true])",
            f"    Hdr = Table.PromoteHeaders(Src, [PromoteAllScalars=true]),\n    Result = Table.TransformColumnTypes(Hdr, {{{tps}}}, \"en-US\")")
        return mtable(name, cols, m)
    TS, S, D, N = "type datetime", "type text", "type number", "Int64.Type"
    def c(n, t): return col(n, {"type text": "string", "type number": "double", "Int64.Type": "int64", "type datetime": "dateTime"}[t],
                         summarize="sum" if t in (D, N) else "none")
    spec = {
        "orders": ("olist_orders_dataset.csv", {"order_id": S, "customer_id": S, "order_status": S, "order_purchase_timestamp": TS,
                   "order_approved_at": TS, "order_delivered_carrier_date": TS, "order_delivered_customer_date": TS,
                   "order_estimated_delivery_date": TS}),
        "order_items": ("olist_order_items_dataset.csv", {"order_id": S, "order_item_id": N, "product_id": S, "seller_id": S,
                        "shipping_limit_date": TS, "price": D, "freight_value": D}),
        "customers": ("olist_customers_dataset.csv", {"customer_id": S, "customer_unique_id": S, "customer_zip_code_prefix": S,
                      "customer_city": S, "customer_state": S}),
        "sellers": ("olist_sellers_dataset.csv", {"seller_id": S, "seller_zip_code_prefix": S, "seller_city": S, "seller_state": S}),
        "products": ("olist_products_dataset.csv", {"product_id": S, "product_category_name": S, "product_name_lenght": D,
                     "product_description_lenght": D, "product_photos_qty": D, "product_weight_g": D, "product_length_cm": D,
                     "product_height_cm": D, "product_width_cm": D}),
        "payments": ("olist_order_payments_dataset.csv", {"order_id": S, "payment_sequential": N, "payment_type": S,
                     "payment_installments": N, "payment_value": D}),
        "reviews": ("olist_order_reviews_dataset.csv", {"review_id": S, "order_id": S, "review_score": N, "review_comment_title": S,
                    "review_comment_message": S, "review_creation_date": TS, "review_answer_timestamp": TS}),
        "geolocation": ("olist_geolocation_dataset.csv", {"geolocation_zip_code_prefix": S, "geolocation_lat": D,
                        "geolocation_lng": D, "geolocation_city": S, "geolocation_state": S}),
    }
    t = [raw(k, f, [c(n, ty) for n, ty in cols.items()], cols) for k, (f, cols) in spec.items()]
    bm = [
        ms("GMV", "SUM ( order_items[price] )", CUR, "m"),
        ms("Orders", "COUNTROWS ( orders )", INT, "m"),
        ms("Late Rate %", """DIVIDE (
    COUNTROWS ( FILTER ( orders, orders[order_delivered_customer_date] > orders[order_estimated_delivery_date] ) ),
    COUNTROWS ( FILTER ( orders, NOT ISBLANK ( orders[order_delivered_customer_date] ) ) ) )""", PCT, "m"),
        ms("Avg Review", "AVERAGE ( reviews[review_score] )", DEC2, "m"),
        ms("Avg Review Late", """AVERAGEX (
    FILTER ( reviews, RELATED ( orders[order_delivered_customer_date] ) > RELATED ( orders[order_estimated_delivery_date] ) ),
    reviews[review_score] )""", DEC2, "m"),
        ms("Customers", "DISTINCTCOUNT ( customers[customer_unique_id] )", INT, "m"),
        ms("AOV", "SUM ( payments[payment_value] ) / COUNTROWS ( orders )", CUR, "m"),
    ]
    t.insert(0, mtable("_Measures", [col("x", "string", hidden=True)], 'let Src = #table(type table [x = text], {}) in Src', measures=bm))
    return t

before_rels = [("order_items", "order_id", "orders", "order_id"), ("orders", "customer_id", "customers", "customer_id"),
               ("order_items", "seller_id", "sellers", "seller_id"), ("order_items", "product_id", "products", "product_id"),
               ("payments", "order_id", "orders", "order_id"), ("reviews", "order_id", "orders", "order_id")]

if BEFORE:
    tables, rel_list = before_tables(), before_rels
else:
    tables, rel_list = opt_tables(), rels

relationships = []
for i, (ft, fc, tt, tc) in enumerate(rel_list):
    r = {"name": f"r{i}", "fromTable": ft, "fromColumn": fc, "toTable": tt, "toColumn": tc}
    if BEFORE and ft in ("payments", "reviews", "order_items"):
        r["crossFilteringBehavior"] = "bothDirections"
    if BEFORE and ft == "reviews":      # reviews has duplicate order_id rows -> many-to-many in the naive draft
        r["fromCardinality"] = "many"; r["toCardinality"] = "many"
    relationships.append(r)

model_obj = {"culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3", "sourceQueryCulture": "en-US",
             "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
             "tables": tables, "relationships": relationships,
             "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "1" if BEFORE else "0"}]}
if not BEFORE:
    model_obj["roles"] = roles
    for t in tables:
        if t["name"] == "dim_date":
            for c in t["columns"]:
                if c["name"] == "date": c["isKey"] = True
model = {"name": NAME, "compatibilityLevel": 1567, "model": model_obj}

# ======================================================================= REPORT
NAVY, TEAL, CORAL, GOLD, GREY, BG = "#14213D", "#0F9D8A", "#E4572E", "#F2A541", "#6B7A90", "#F3F5F9"
theme = {
    "name": "Olist Executive", "dataColors": [TEAL, NAVY, GOLD, CORAL, "#5B8DEF", "#9B5DE5", "#43AA8B", "#F28482"],
    "background": "#FFFFFF", "foreground": NAVY, "tableAccent": TEAL, "good": TEAL, "bad": CORAL, "neutral": GOLD,
    "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": NAVY},
                    "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 24, "color": NAVY},
                    "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": GREY}},
    "visualStyles": {"*": {"*": {
        "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
        "border": [{"show": True, "color": {"solid": {"color": "#E3E8F0"}}, "radius": 12}],
        "dropShadow": [{"show": True, "preset": "BottomRight", "color": {"solid": {"color": "#CBD3E1"}}}],
        "title": [{"show": True, "fontColor": {"solid": {"color": NAVY}}, "fontSize": 11}],
        "padding": [{"top": 8, "bottom": 8, "left": 10, "right": 10}]}},
        "page": {"*": {"background": [{"color": {"solid": {"color": BG}}, "transparency": 0}],
                       "outspace": [{"color": {"solid": {"color": BG}}}]}}},
}
ALIAS = {"_Measures": "m", F: "f", I: "i", "dim_customer": "c", "dim_seller": "s", "dim_product": "p", "dim_date": "d",
         "Late Reduction %": "w"}


def lit(v):
    if isinstance(v, bool): return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)): return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + v + "'"}}}


def colour(c): return {"solid": {"color": lit(c)}}


def field(ref):
    tbl, prop = ref.split(".", 1)
    kind = "Measure" if tbl == "_Measures" else "Column"
    return {kind: {"Expression": {"SourceRef": {"Source": ALIAS[tbl]}}, "Property": prop}, "Name": ref}


def hier(ref):
    tbl, h, lvl = ref.split(".")
    return {"HierarchyLevel": {"Expression": {"Hierarchy": {"Expression": {"SourceRef": {"Source": ALIAS[tbl]}}, "Hierarchy": h}},
                               "Level": lvl}, "Name": ref}


_vid = [0]


def container(x, y, w, h, sv):
    _vid[0] += 1
    cfg = {"name": f"v{_vid[0]:03d}", "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": _vid[0]*100, "width": w, "height": h}}],
           "singleVisual": sv}
    return {"x": x, "y": y, "z": _vid[0]*100, "width": w, "height": h, "config": json.dumps(cfg), "filters": "[]"}


def visual(vtype, x, y, w, h, roles=None, title=None, objects=None, vc=None, sort=None):
    sv = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if roles:
        refs = [r for lst in roles.values() for r in lst]
        tables = list(dict.fromkeys(r.split(".", 1)[0] for r in refs))
        sv["projections"] = {k: [{"queryRef": r, **({"active": True} if r.count(".") == 2 and i == 0 else {})}
                                 for i, r in enumerate(v)] for k, v in roles.items()}
        sv["prototypeQuery"] = {"Version": 2, "From": [{"Name": ALIAS[t], "Entity": t, "Type": 0} for t in tables],
                                "Select": [hier(r) if r.count(".") == 2 else field(r) for r in dict.fromkeys(refs)]}
        if sort:
            f = field(sort[0]); f.pop("Name")
            sv["prototypeQuery"]["OrderBy"] = [{"Direction": 2 if sort[1] == "desc" else 1, "Expression": f}]
    objects = dict(objects or {})
    if vtype in ("tableEx", "pivotTable"):
        objects.setdefault("grid", [{"properties": {"textSize": lit(9)}}])
        objects.setdefault("columnHeaders", [{"properties": {"fontColor": colour("#FFFFFF"), "backColor": colour(NAVY)}}])
    if objects: sv["objects"] = objects
    vco = dict(vc or {})
    if title: vco["title"] = [{"properties": {"show": lit(True), "text": lit(title)}}]
    if vco: sv["vcObjects"] = vco
    return container(x, y, w, h, sv)


def textbox(x, y, w, h, runs, fill=None):
    paras = []
    for text, size, colr, bold in runs:
        st = {"fontSize": f"{size}pt", "color": colr, "fontFamily": "Segoe UI"}
        if bold: st["fontWeight"] = "bold"
        paras.append({"textRuns": [{"value": text, "textStyle": st}]})
    vc = {"background": [{"properties": {"show": lit(fill is not None), **({"color": colour(fill), "transparency": lit(0)} if fill else {})}}],
          "border": [{"properties": {"show": lit(False)}}], "dropShadow": [{"properties": {"show": lit(False)}}]}
    return container(x, y, w, h, {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paras}}]}, "vcObjects": vc})


def card(x, y, w, h, m, accent=TEAL):
    return visual("card", x, y, w, h, {"Values": [f"_Measures.{m}"]},
                  objects={"labels": [{"properties": {"fontSize": lit(20), "color": colour(NAVY), "labelDisplayUnits": lit(0)}}],
                           "categoryLabels": [{"properties": {"show": lit(True), "color": colour(GREY), "fontSize": lit(9)}}]},
                  vc={"title": [{"properties": {"show": lit(False)}}],
                      "accentBar": [{"properties": {"show": lit(True), "color": colour(accent), "position": lit("Left"), "width": lit(5)}}]})


def kpis(items, y=118, h=78):
    n = len(items); gap = 10; w = (1280 - 40 - gap*(n-1))//n
    return [card(20 + i*(w+gap), y, w, h, m, a) for i, (m, a) in enumerate(items)]


def slicer(x, y, w, h, ref, title, mode="Dropdown"):
    return visual("slicer", x, y, w, h, {"Values": [ref]}, title,
                  objects={"data": [{"properties": {"mode": lit(mode)}}], "header": [{"properties": {"show": lit(False)}}],
                           "selection": [{"properties": {"selectAllCheckboxEnabled": lit(True)}}]})


def header(title, sub, page_no):
    return [textbox(0, 0, 1280, 58, [(title, 18, "#FFFFFF", True), (sub, 9.5, "#BFD0E6", False)], fill=NAVY),
            textbox(1120, 10, 150, 40, [(f"Olist · Page {page_no} of 3", 9, "#BFD0E6", False)], fill=NAVY)]


def slicer_row(y=66):
    return [slicer(20, y, 180, 44, "dim_date.year", "Year"), slicer(210, y, 180, 44, "dim_customer.customer_region", "Customer region"),
            slicer(400, y, 180, 44, "dim_customer.customer_state", "State"),
            slicer(590, y, 260, 44, "dim_product.category", "Product category"),
            visual("card", 860, y, 400, 44, {"Values": ["_Measures.Data Note"]},
                   objects={"labels": [{"properties": {"fontSize": lit(9), "color": colour(GREY)}}],
                            "categoryLabels": [{"properties": {"show": lit(False)}}]},
                   vc={"title": [{"properties": {"show": lit(False)}}], "background": [{"properties": {"show": lit(False)}}],
                       "border": [{"properties": {"show": lit(False)}}], "dropShadow": [{"properties": {"show": lit(False)}}]})]


def sel_fill(metric, c): return {"properties": {"fill": colour(c)}, "selector": {"metadata": metric}}


def cat_fill(table, column, value, c):
    return {"properties": {"fill": colour(c)}, "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
            "Left": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}},
            "Right": {"Literal": {"Value": f"'{value}'"}}}}}]}}


STATUS_COLOURS = [cat_fill(F, "delivery_status", "On time", TEAL), cat_fill(F, "delivery_status", "Late", CORAL),
                  cat_fill(F, "delivery_status", "Not delivered", GREY)]
LEG = {"legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]}

pages = []
if BEFORE:
    ALIAS.update({"customers": "c"})
    p = [textbox(0, 0, 1280, 58, [("Olist - first draft model (before optimization)", 18, "#FFFFFF", True)], fill=NAVY)]
    p += [visual("card", 20 + i*250, 80, 240, 90, {"Values": [f"_Measures.{m}"]}) for i, m in enumerate(["GMV", "Orders", "Late Rate %", "Avg Review", "Customers"])]
    p.append(visual("clusteredColumnChart", 20, 190, 1240, 300, {"Category": ["customers.customer_state"], "Y": ["_Measures.GMV"]},
                    "GMV by state", sort=("_Measures.GMV", "desc")))
    pages.append(("Draft", p))
else:
    # ---------------- page 1: executive summary
    p = header("Executive Summary  |  Late deliveries are Olist's #1 driver of bad reviews",
               "Brazilian e-commerce marketplace · 99k orders · consultant view for Olist leadership", 1)
    p += slicer_row()
    p += kpis([("GMV", TEAL), ("Orders", TEAL), ("AOV", TEAL), ("On-Time %", NAVY), ("Avg Review", GOLD), ("NPS Proxy", GOLD)])
    p.append(visual("card", 20, 204, 1240, 46, {"Values": ["_Measures.Headline"]},
                    objects={"labels": [{"properties": {"fontSize": lit(13), "color": colour(CORAL)}}],
                             "categoryLabels": [{"properties": {"show": lit(False)}}]},
                    vc={"title": [{"properties": {"show": lit(False)}}],
                        "accentBar": [{"properties": {"show": lit(True), "color": colour(CORAL), "position": lit("Left"), "width": lit(6)}}]}))
    p.append(visual("lineClusteredColumnComboChart", 20, 260, 760, 220,
                    {"Category": ["dim_date.year_month"], "Y": ["_Measures.GMV"], "Y2": ["_Measures.Late Rate % (trend)"]},
                    "GMV grew 3x; late deliveries spiked in the peaks (Nov-17, Feb/Mar-18)",
                    objects=LEG | {"dataPoint": [sel_fill("_Measures.GMV", TEAL), sel_fill("_Measures.Late Rate % (trend)", CORAL)]},
                    sort=("dim_date.year_month", "asc")))
    p.append(visual("clusteredColumnChart", 790, 260, 470, 220,
                    {"Category": ["fact_orders.delivery_status"], "Y": ["_Measures.Avg Review"]},
                    "Average review: on time vs late",
                    objects={"labels": [{"properties": {"show": lit(True)}}], "dataPoint": STATUS_COLOURS,
                             "valueAxis": [{"properties": {"start": lit(0), "end": lit(5)}}]}, sort=("_Measures.Avg Review", "desc")))
    p.append(visual("clusteredBarChart", 20, 490, 400, 210,
                    {"Category": ["dim_customer.customer_region"], "Y": ["_Measures.Late Rate %"]},
                    "Late rate by customer region", objects={"labels": [{"properties": {"show": lit(True)}}],
                    "dataPoint": [{"properties": {"fill": colour(CORAL)}}]}, sort=("_Measures.Late Rate %", "desc")))
    p.append(visual("donutChart", 430, 490, 380, 210, {"Category": ["fact_orders.delivery_status"], "Y": ["_Measures.Bad Reviews"]},
                    "Who writes the 1-2 star reviews?", objects={"legend": [{"properties": {"show": lit(True), "position": lit("Right")}}],
                    "labels": [{"properties": {"labelStyle": lit("Percent of total")}}], "dataPoint": STATUS_COLOURS}))
    p.append(visual("clusteredBarChart", 820, 490, 440, 210, {"Category": ["dim_product.category"], "Y": ["_Measures.GMV"]},
                    "Top categories by GMV", objects={"labels": [{"properties": {"show": lit(True), "labelDisplayUnits": lit(1000)}}],
                    "dataPoint": [{"properties": {"fill": colour(TEAL)}}]}, sort=("_Measures.GMV", "desc")))
    pages.append(("1 Executive Summary", p))

    # ---------------- page 2: drill-down
    p = header("Drill-down  |  Region ➜ State ➜ City, categories and sellers",
               "Use the + icons in the matrix to drill from region to state to city. Click any bar to cross-filter.", 2)
    p += slicer_row()
    p += kpis([("Customers", TEAL), ("Repeat Customer %", TEAL), ("Avg Delivery Days", NAVY), ("Avg Promised Days", NAVY),
               ("Late Rate %", CORAL), ("Bad Review %", CORAL)])
    p.append(visual("pivotTable", 20, 206, 620, 290,
                    {"Rows": ["dim_customer.Geography.Region", "dim_customer.Geography.State", "dim_customer.Geography.City"],
                     "Values": ["_Measures.Orders", "_Measures.GMV", "_Measures.Avg Delivery Days", "_Measures.Late Rate %",
                                "_Measures.Avg Review"]},
                    "Geography drill-down", sort=("_Measures.GMV", "desc")))
    p.append(visual("clusteredBarChart", 650, 206, 610, 290,
                    {"Category": ["dim_product.category"], "Y": ["_Measures.Item Late Rate %", "_Measures.Bad Review %"]},
                    "Categories: late rate vs bad-review rate", objects=LEG | {"dataPoint": [
                        sel_fill("_Measures.Item Late Rate %", CORAL), sel_fill("_Measures.Bad Review %", NAVY)]},
                    sort=("_Measures.Item Late Rate %", "desc")))
    p.append(visual("tableEx", 20, 506, 820, 196,
                    {"Values": ["dim_seller.seller", "dim_seller.seller_state", "_Measures.Items Sold", "_Measures.GMV",
                                "_Measures.Item Late Rate %", "_Measures.Item Avg Review", "_Measures.Avg Distance km"]},
                    "Seller league table (sorted by GMV)", sort=("_Measures.GMV", "desc"),
                    objects={"total": [{"properties": {"totals": lit(True)}}]}))
    p.append(visual("clusteredColumnChart", 850, 506, 410, 196, {"Category": ["dim_date.weekday"], "Y": ["_Measures.Orders"]},
                    "Orders by weekday", objects={"dataPoint": [{"properties": {"fill": colour(TEAL)}}]},
                    sort=("dim_date.weekday", "asc")))
    pages.append(("2 Drill-down", p))

    # ---------------- page 3: diagnostics
    p = header("Diagnostics  |  Why orders are late, and what fixing it is worth",
               f"Causal effect from propensity-score matching: a late order is {ATT_BAD:.0%} more likely to get a 1-2 star review", 3)
    p += slicer_row()
    wi = slicer(20, 118, 200, 120, "Late Reduction %.Late Reduction %", "What-if: cut late deliveries by", mode="Dropdown")
    cfg = json.loads(wi["config"]); cfg["singleVisual"]["objects"]["selection"] = [{"properties": {"singleSelect": lit(True)}}]
    wi["config"] = json.dumps(cfg); p.append(wi)
    p.append(visual("card", 230, 118, 250, 120, {"Values": ["_Measures.Late Orders Avoided"]},
                    objects={"labels": [{"properties": {"fontSize": lit(22), "color": colour(NAVY)}}]},
                    vc={"accentBar": [{"properties": {"show": lit(True), "color": colour(TEAL), "position": lit("Left"), "width": lit(5)}}]}))
    p.append(visual("card", 490, 118, 250, 120, {"Values": ["_Measures.Bad Reviews Avoided"]},
                    objects={"labels": [{"properties": {"fontSize": lit(22), "color": colour(TEAL)}}]},
                    vc={"accentBar": [{"properties": {"show": lit(True), "color": colour(TEAL), "position": lit("Left"), "width": lit(5)}}]}))
    p.append(visual("multiRowCard", 750, 118, 510, 120,
                    {"Values": ["_Measures.Bad Review %", "_Measures.Projected Bad Review %", "_Measures.Avg Review", "_Measures.Projected Avg Review"]},
                    "Today vs projected"))
    p.append(visual("lineChart", 20, 248, 620, 220, {"Category": ["fact_orders.delay_bucket"], "Y": ["_Measures.Avg Review (delivered)"]},
                    "Review collapses as soon as the promise is missed", objects={"dataPoint": [{"properties": {"fill": colour(CORAL)}}],
                    "labels": [{"properties": {"show": lit(True)}}]}, sort=("fact_orders.delay_bucket", "asc")))
    p.append(visual("clusteredColumnChart", 650, 248, 610, 220,
                    {"Category": ["fact_order_items.distance_band"], "Y": ["_Measures.Item Late Rate % (known distance)"]},
                    "Late rate rises with seller-to-customer distance", objects={"labels": [{"properties": {"show": lit(True)}}],
                    "dataPoint": [{"properties": {"fill": colour(GOLD)}}]}, sort=("fact_order_items.distance_band", "asc")))
    p.append(visual("scatterChart", 20, 478, 620, 224,
                    {"Category": ["dim_seller.seller"], "X": ["_Measures.Seller Late Rate % (30+ items)"],
                     "Y": ["_Measures.Seller Avg Review (30+ items)"], "Size": ["_Measures.GMV"]},
                    "Sellers with 30+ items: late rate vs review (bubble = GMV)",
                    objects={"dataPoint": [{"properties": {"fill": colour(NAVY)}}]}))
    p.append(visual("lineChart", 650, 478, 610, 224, {"Category": ["dim_date.year_month"],
                    "Y": ["_Measures.Avg Delivery Days (trend)", "_Measures.Avg Promised Days (trend)"]},
                    "Olist promises ~24 days but delivers in ~12: the problem is the tail, not the average",
                    objects=LEG | {"dataPoint": [sel_fill("_Measures.Avg Delivery Days (trend)", NAVY),
                                                 sel_fill("_Measures.Avg Promised Days (trend)", GOLD)]},
                    sort=("dim_date.year_month", "asc")))
    pages.append(("3 Diagnostics", p))

sections = [{"name": f"ReportSection{i+1}", "displayName": n, "displayOption": 1, "width": 1280, "height": 720,
             "filters": "[]", "config": "{}", "visualContainers": v, "ordinal": i} for i, (n, v) in enumerate(pages)]
report = {"config": json.dumps({"version": "5.59", "themeCollection": {"customTheme": {"name": "OlistTheme.json", "version": "5.59", "type": 2}},
                                "activeSectionIndex": 0, "objects": {"outspacePane": [{"properties": {"expanded": lit(False)}}]}}),
          "layoutOptimization": 0,
          "resourcePackages": [{"resourcePackage": {"name": "RegisteredResources", "type": 1, "disabled": False,
                                                    "items": [{"type": 202, "path": "OlistTheme.json", "name": "OlistTheme.json"}]}}],
          "sections": sections}

if os.path.isdir(OUT): shutil.rmtree(OUT)
dump(os.path.join(OUT, f"{NAME}.pbip"), {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                          "settings": {"enableAutoRecovery": True}})
dump(os.path.join(SM, "definition.pbism"), {"version": "1.0", "settings": {}})
dump(os.path.join(SM, "model.bim"), model)
dump(os.path.join(RP, "definition.pbir"), {"version": "1.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
dump(os.path.join(RP, "report.json"), report)
dump(os.path.join(RP, "StaticResources", "RegisteredResources", "OlistTheme.json"), theme)
print("Built", OUT)
