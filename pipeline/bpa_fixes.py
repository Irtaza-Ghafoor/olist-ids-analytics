"""Apply Microsoft's official Best Practice Analyzer rules (BPARules.json, Tabular Editor) to the optimized model.

Every rule is fixed. A rule is ignored only where it conflicts with a deliberate design choice, and then
only on that object, with a BestPracticeAnalyzer_IgnoreRules annotation and the reason recorded in
IGNORED below. This is the standard Tabular Editor mechanism.
"""
import json, re

PCT_OFFICIAL = "#,0.0%;-#,0.0%;#,0.0%"

TABLE_DESC = {
    "_Measures": "Home table for all DAX measures, organised in display folders (Sales, Delivery, Reviews, Impact, Labels, Chart helpers).",
    "fact_orders": "One row per order (99,441). Grain: order. Delivery timing, lateness flag, payment and the order's review score.",
    "fact_order_items": "One row per order item (112,650). Grain: item. Price, freight, seller-customer distance and the order's review.",
    "dim_customer": "Customer dimension (unique customer). Carries the Region > State > City geography used for drill-down and RLS.",
    "dim_seller": "Seller dimension with an anonymised seller label and seller location.",
    "dim_product": "Product dimension with the English category name and physical attributes.",
    "dim_date": "Calendar dimension (marked date table) used for all time intelligence.",
    "Late Reduction %": "What-if parameter: the share of late deliveries Olist could remove. Drives the Impact measures.",
    "security_user_region": "Hidden security table mapping a manager's e-mail to the region they may see (dynamic RLS).",
}
COL_DESC = {
    "order_status": "Order lifecycle status from Olist (delivered, shipped, canceled ...).",
    "payment_type": "Main payment method of the order.",
    "payment_installments": "Number of instalments chosen for the main payment.",
    "items_count": "Number of items in the order.",
    "item_value": "Sum of item prices in the order (R$).",
    "freight_value": "Freight charged (R$).",
    "payment_value": "Total paid by the customer (R$).",
    "is_delivered": "TRUE when the order reached the customer.",
    "is_late": "TRUE when delivered after the estimated (promised) delivery date.",
    "delivery_days": "Days from purchase to delivery to the customer.",
    "delay_days": "Delivered date minus promised date in days (negative = early).",
    "promised_days": "Days from purchase to the promised delivery date.",
    "review_score": "Customer review score 1-5 (one review per order after de-duplication).",
    "delivery_status": "On time / Late / Not delivered - computed in the Gold layer.",
    "delay_bucket": "Banded delay_days for the review-vs-delay chart (computed in Gold).",
    "price": "Item price (R$).",
    "distance_km": "Great-circle (haversine) distance between seller and customer zip centroids, in km.",
    "distance_band": "Banded seller-customer distance (computed in Gold).",
    "customer_city": "Customer city.", "customer_state": "Customer state (UF).", "customer_region": "Customer macro-region of Brazil; also the RLS filter column.",
    "seller": "Anonymised seller label (Seller 0001 ...).", "seller_city": "Seller city.", "seller_state": "Seller state (UF).",
    "seller_region": "Seller macro-region of Brazil.",
    "category": "Product category translated to English.", "product_weight_g": "Product weight in grams.",
    "product_photos_qty": "Number of product photos in the listing.",
    "date": "Calendar date.", "year": "Calendar year.", "quarter": "Calendar quarter (Q1-Q4).", "month": "Month name (sorted by month number).",
    "year_month": "Year-month label, e.g. 2018-03 (sorted chronologically).", "weekday": "Day of week (sorted Mon-Sun).",
    "is_weekend": "TRUE on Saturday and Sunday.", "email": "Manager sign-in e-mail (matched with USERPRINCIPALNAME).", "region": "Region the manager is allowed to see.", "Late Reduction %": "What-if value: fraction of late deliveries removed.",
}
# rule id -> reason, applied per object below
IGNORED = {
    ("Table", "*snake_case*", "FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED"):
        "Table names deliberately match the Gold/Lakehouse snake_case names (fact_orders, dim_customer ...) for lineage.",
    ("Role", "*", "REMOVE_ROLES_WITH_NO_MEMBERS"):
        "Members are assigned per environment in the Power BI service, never stored in the model file.",
    ("Table", "_Measures / Late Reduction % / security_user_region", "ENSURE_TABLES_HAVE_RELATIONSHIPS"):
        "Measure table, disconnected what-if parameter and RLS lookup table are disconnected by design.",
    ("Column", "_Measures[x]", "UNNECESSARY_COLUMNS"):
        "Placeholder column required for a table that only holds measures.",
    ("Measure", "Headline, Data Note", "PROVIDE_FORMAT_STRING_FOR_MEASURES + INTEGER_FORMATTING"):
        "Text measures that build sentences; a numeric format string does not apply.",
    ("Measure", "review-score measures", "INTEGER_FORMATTING"):
        "Review averages need two decimals: 4.09 vs 4.12 is a meaningful difference on a 1-5 scale.",
}


def _ignore(obj, *rule_ids):
    ann = obj.setdefault("annotations", [])
    ann[:] = [a for a in ann if a["name"] != "BestPracticeAnalyzer_IgnoreRules"]
    ann.append({"name": "BestPracticeAnalyzer_IgnoreRules", "value": json.dumps({"RuleIDs": list(rule_ids)})})


def _expr(m):
    e = m["expression"]
    return e if isinstance(e, str) else "\n".join(e)


def apply_bpa_fixes(model):
    tables = model["tables"]
    measures = [m for t in tables for m in t.get("measures", [])]
    all_dax = "\n".join(_expr(m) for m in measures)
    sort_targets = {(t["name"], c["sortByColumn"]) for t in tables for c in t["columns"] if c.get("sortByColumn")}
    hier_cols = {(t["name"], l["column"]) for t in tables for h in t.get("hierarchies", []) for l in h["levels"]}
    rel_to = {(r["toTable"], r["toColumn"]) for r in model.get("relationships", [])}

    for t in tables:
        tn = t["name"]
        if not t.get("isHidden"):
            t["description"] = TABLE_DESC.get(tn, tn)
        if tn != tn[:1].upper() + tn[1:]:
            _ignore(t, "FIRST_LETTER_OF_OBJECTS_MUST_BE_CAPITALIZED",
                    *(["ENSURE_TABLES_HAVE_RELATIONSHIPS"] if tn in ("_Measures", "security_user_region") else []))
        if tn in ("Late Reduction %", "_Measures"):
            _ignore(t, "ENSURE_TABLES_HAVE_RELATIONSHIPS")
        for c in t["columns"]:
            cn = c["name"]
            if c["dataType"] == "double":                       # [Performance] Do not use floating point data types
                c["dataType"] = "decimal"
            if (tn, cn) in rel_to and t.get("dataCategory") != "Time":   # [Formatting] Mark primary keys
                c["isKey"] = True
            if tn.startswith("fact_") and re.search(          # [Formatting] Hide fact table columns
                    rf"(?i)(SUM|AVERAGE|COUNT|COUNTBLANK|MIN|MAX|DISTINCTCOUNT)\s*\(\s*'?{re.escape(tn)}'?\[{re.escape(cn)}\]\s*\)", all_dax):
                c["isHidden"] = True
            if "date" in cn.lower() and c["dataType"] == "dateTime":
                c["formatString"] = "mm/dd/yyyy"
            if not c.get("isHidden"):
                c["description"] = COL_DESC.get(cn, cn.replace("_", " "))
            hidden = c.get("isHidden") or t.get("isHidden")
            if hidden and (tn, cn) not in sort_targets and (tn, cn) not in hier_cols and not c.get("sortByColumn"):
                c["isAvailableInMdx"] = False                   # [Performance] IsAvailableInMdx false on non-attribute columns
            if tn == "_Measures" and cn == "x":
                _ignore(c, "UNNECESSARY_COLUMNS")

    for m in measures:
        f = m.get("formatString", "")
        name = m["name"]
        if name in ("Headline", "Data Note"):
            m.pop("formatString", None)
            _ignore(m, "PROVIDE_FORMAT_STRING_FOR_MEASURES", "INTEGER_FORMATTING")
        elif "%" in f:
            m["formatString"] = PCT_OFFICIAL
        elif f in ("0.0",):
            m["formatString"] = "#,0.0"
        elif f in ("0", "#,##0"):
            m["formatString"] = "#,0"
        elif f == "0.00":
            m["formatString"] = "#,0.00"
            _ignore(m, "INTEGER_FORMATTING")

    for r in model.get("roles", []):
        _ignore(r, "REMOVE_ROLES_WITH_NO_MEMBERS")
    return model
