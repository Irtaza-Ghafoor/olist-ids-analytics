"""One-command, reproducible rebuild of the whole Olist project.

    python run_pipeline.py                     # rebuild everything from data/bronze
    python run_pipeline.py --drop <folder>     # late data drop: land new/updated CSVs in Bronze first, then rebuild
    python run_pipeline.py --from 3            # restart from a stage (1=Silver, 2=Gold, 3=Core, 4=Track 4, 5=Power BI + docs)

Stages
  0 Bronze   : extract archive.zip (if bronze is empty) and land any late-drop CSVs (appended + de-duplicated)
  1 Silver   : notebooks/01_bronze_to_silver.ipynb        (cleaning + 22 Great Expectations checks)
  2 Gold     : notebooks/02_silver_to_gold_star_schema.ipynb (star schema + integrity checks)
  3 Core     : notebooks/03_core_analysis_delivery_vs_reviews.ipynb
  4 Track 4  : notebooks/04_track4_data_science_stats.ipynb (tests, Bayesian A/B, survival, causal)
  5 Outputs  : Power BI PBIP (optimized + before), diagrams, memo, appendix, deck
Open PowerBI/Olist Analytics.pbip and press Refresh afterwards to load the new Gold data.
"""
import argparse, glob, os, shutil, subprocess, sys, time, zipfile
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
BRONZE, PIPE = os.path.join(ROOT, "data", "bronze"), os.path.join(ROOT, "pipeline")
KEYS = {"olist_orders_dataset.csv": ["order_id"], "olist_order_items_dataset.csv": ["order_id", "order_item_id"],
        "olist_customers_dataset.csv": ["customer_id"], "olist_sellers_dataset.csv": ["seller_id"],
        "olist_products_dataset.csv": ["product_id"], "olist_order_payments_dataset.csv": ["order_id", "payment_sequential"],
        "olist_order_reviews_dataset.csv": ["review_id", "order_id"], "product_category_name_translation.csv": ["product_category_name"],
        "olist_geolocation_dataset.csv": None}

def bronze(drop):
    os.makedirs(BRONZE, exist_ok=True)
    if not glob.glob(os.path.join(BRONZE, "*.csv")):
        zipfile.ZipFile(os.path.join(ROOT, "archive.zip")).extractall(BRONZE); print("  extracted archive.zip -> bronze")
    if not drop:
        return
    for f in sorted(glob.glob(os.path.join(drop, "*.csv"))):
        name, target = os.path.basename(f), os.path.join(BRONZE, os.path.basename(f))
        new = pd.read_csv(f, dtype=str)
        if name not in KEYS:
            print(f"  ! skipped unknown file {name}"); continue
        old = pd.read_csv(target, dtype=str)
        missing = set(old.columns) - set(new.columns)
        if missing:
            sys.exit(f"  ! schema drift in {name}: missing columns {missing} - fix the drop before loading")
        both = pd.concat([old, new[old.columns]], ignore_index=True)       # extra columns in the drop are ignored
        both = both.drop_duplicates(subset=KEYS[name], keep="last") if KEYS[name] else both.drop_duplicates()
        shutil.copy(target, target + ".bak")
        both.to_csv(target, index=False)
        print(f"  {name}: {len(old):,} -> {len(both):,} rows (+{len(both)-len(old):,})")

def run(script, *args):
    t = time.time(); print(f"  running {script} {' '.join(args)}")
    subprocess.run([sys.executable, script, *args], cwd=PIPE, check=True)
    print(f"    done in {time.time()-t:.0f}s")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--drop"); ap.add_argument("--from", dest="start", type=int, default=0)
    a = ap.parse_args()
    stages = [("Bronze", lambda: bronze(a.drop)),
              ("Silver", lambda: run("make_01_silver.py")),
              ("Gold", lambda: run("make_02_gold.py")),
              ("Core analysis", lambda: run("make_03_core.py")),
              ("Track 4 statistics", lambda: run("make_04_track4.py")),
              ("Power BI + documents", lambda: [run("build_powerbi.py"), run("build_powerbi.py", "--before"),
                                                run("make_diagrams.py"), run("make_docs.py")])]
    for i, (name, fn) in enumerate(stages):
        if i >= a.start:
            print(f"[{i}] {name}"); fn()
    print("Pipeline complete. Refresh the Power BI report to load the new data.")
