"""Architecture (Bronze/Silver/Gold) and star-schema diagrams for the deck."""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import style
style.apply()

def card(ax, x, y, w, h, title, lines, col):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.04", fc="white", ec=col, lw=2.2))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.16), w, 0.16, boxstyle="round,pad=0.02,rounding_size=0.04", fc=col, ec=col))
    ax.text(x + w / 2, y + h - 0.08, title, ha="center", va="center", color="white", fontweight="bold", fontsize=11)
    for i, l in enumerate(lines):
        ax.text(x + 0.05, y + h - 0.3 - i * 0.11, l, fontsize=8.6, va="center", color="#222")

def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", lw=2, color=style.GREY))

# --- architecture
fig, ax = plt.subplots(figsize=(14, 4.6)); ax.set_xlim(0, 5.25); ax.set_ylim(0, 1.25); ax.axis("off")
B = "#B08D57"; Sv = "#8E9AAF"; G = style.GOLD
card(ax, 0.02, 0.1, 0.95, 1.05, "SOURCE", ["Kaggle Olist", "9 CSV files", "~1.55M rows", "+ late data drop"], style.GREY)
card(ax, 1.07, 0.1, 0.95, 1.05, "BRONZE", ["Fabric Lakehouse /Files", "Raw CSVs, unchanged", "Ingest: pipeline /", "Dataflow Gen2"], B)
card(ax, 2.12, 0.1, 0.95, 1.05, "SILVER", ["pandas notebook 01", "Types, dedup, translate", "Delivery features", "22 Great Expectations (pass)"], Sv)
card(ax, 3.17, 0.1, 0.95, 1.05, "GOLD", ["notebook 02: star schema", "2 facts + 4 dims", "int32 surrogate keys", "Integrity checks (pass)"], G)
card(ax, 4.22, 0.1, 1.0, 1.05, "SERVE + ANALYSE", ["Power BI semantic model", "DAX + RLS by region", "Notebooks 03-04:", "stats, survival, causal"], style.TEAL)
for x in (0.97, 2.02, 3.07, 4.12): arrow(ax, x, 0.62, x + 0.1, 0.62)
fig.suptitle("Medallion architecture: from raw CSVs to decisions", fontweight="bold", fontsize=14)
style.save(fig, "11_architecture")

# --- star schema
fig, ax = plt.subplots(figsize=(12, 6.2)); ax.set_xlim(0, 4); ax.set_ylim(0, 2.1); ax.axis("off")
card(ax, 1.35, 0.95, 1.3, 0.95, "fact_order_items (112,650)", ["order_key, item_no", "customer/seller/product/date_key", "price, freight_value", "distance_km, is_late"], style.CORAL)
card(ax, 1.35, 0.05, 1.3, 0.75, "fact_orders (99,441)", ["order_key, customer_key, date_key", "delivery_days, delay_days, is_late", "review_score, payment_value"], style.CORAL)
card(ax, 0.02, 1.25, 1.05, 0.75, "dim_customer", ["customer_key (int)", "city, state, region", "Geography hierarchy"], style.NAVY)
card(ax, 2.93, 1.25, 1.05, 0.75, "dim_seller", ["seller_key (int)", "city, state, region"], style.NAVY)
card(ax, 2.93, 0.2, 1.05, 0.75, "dim_product", ["product_key (int)", "category (English)", "weight, photos"], style.NAVY)
card(ax, 0.02, 0.2, 1.05, 0.75, "dim_date", ["date_key (int)", "year, month, weekday", "marked date table"], style.NAVY)
for (a, b, c, d) in [(1.07, 1.62, 1.35, 1.5), (2.93, 1.62, 2.65, 1.5), (2.93, 0.6, 2.65, 1.2), (1.07, 0.6, 1.35, 1.1), (1.07, 1.5, 1.35, 0.5), (1.07, 0.5, 1.35, 0.4)]:
    arrow(ax, a, b, c, d)
ax.text(2, 2.07, "1:* single-direction relationships  |  RLS: dim_customer[customer_region]  |  40+ DAX measures in display folders",
        ha="center", fontsize=9.5, color=style.GREY)
fig.suptitle("Gold star schema and Power BI semantic layer", fontweight="bold", fontsize=14)
style.save(fig, "12_star_schema")

