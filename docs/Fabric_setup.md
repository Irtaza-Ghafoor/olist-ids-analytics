# Landing Bronze in Microsoft Fabric (core-track ingest step)

## What was done (3 Dec 2026)
- **Workspace:** `Olist-IDS-IrtazaAhmed`.
  - Workspace type: **Fabric**, on Fabric capacity `kqm` (Sweden Central).
  - The Power BI trial is active.
- **Lakehouse:** `olist_lakehouse` (with Lakehouse schemas).
- **Bronze:** all 9 raw Olist CSVs uploaded unchanged to `Files/bronze/` (about 121 MB in total).
  - Evidence: `reports/figures/fabric_01_bronze_upload.jpg` and `fabric_02_lakehouse_bronze.jpg`.
- **Delta:** `olist_orders_dataset.csv` was loaded into the Delta table `dbo.olist_orders_dataset` using "Load to Tables".
  - Evidence: `reports/figures/fabric_03_delta_table.jpg`.
- **Data Factory pipeline (ingest orchestration):** the Data pipeline `pl_ingest_bronze` has one Notebook activity, "Load Bronze CSVs to Delta".
  - The activity runs the notebook `nb_bronze_to_delta`, whose source is `fabric/nb_bronze_to_delta.py`.
  - The notebook reads every CSV in `Files/bronze` and writes it to a Delta table `bronze_<name>`, with audit columns `_ingested_at` and `_source_file`.
  - Result: 9 Delta tables, with row counts matching the CSVs (orders 99,441; order_items 112,650; reviews 99,224; geolocation 1,000,163 ...).
  - Evidence: `reports/figures/fabric_04_notebook_bronze_delta.jpg` (notebook output) and `fabric_05_pipeline_run_succeeded.jpg` (pipeline run Succeeded, 9 min 49 s, 4 Dec 2026).
  - Re-running the pipeline after the late data drop reloads Bronze idempotently, because it overwrites with the schema.
- **Silver and Gold:** these run in the project notebooks against the identical local mirror (`data/bronze|silver|gold`). Step 5 below shows how to run the same notebooks inside Fabric.

## Full recipe

1. Go to app.fabric.microsoft.com and create a **Workspace**, `Olist-IDS-IrtazaAhmed`, using the Trial / Fabric capacity.
2. In the workspace, select **New item -> Lakehouse** and name it `olist_lakehouse`.
3. Choose **New item -> Data pipeline**, name it `pl_ingest_bronze`, and add a **Copy data** activity.
   - Source: the 9 Olist CSVs. Upload them first to `Files/landing/`, or point the activity at a file share or HTTP source.
   - Destination: Lakehouse `olist_lakehouse`, **Files/bronze/** (keep the format as CSV, binary copy).
   - Alternative: a **Dataflow Gen2** with 9 queries, each writing a Lakehouse table `bronze_<name>`.
4. Run the pipeline. Take a screenshot of the successful run and of the Files/bronze folder as process evidence.
5. Open a **Notebook** attached to the Lakehouse.
   - Paste in the cells from `notebooks/01_bronze_to_silver.ipynb` and `02_silver_to_gold_star_schema.ipynb`.
   - Change the paths from `../data/bronze` to `/lakehouse/default/Files/bronze`.
   - Save the outputs with `df.to_parquet('/lakehouse/default/Files/silver/...')`, or as Delta tables with `spark.createDataFrame(df).write.saveAsTable('gold_fact_orders')`.
6. For the Power BI semantic model: either keep the PBIP (Import mode, parquet source) or create a Direct Lake semantic model on the Gold Delta tables.
7. Export the workspace via **Git integration** (Workspace settings -> Git integration -> connect the GitHub repo) to satisfy "Fabric workspace (or exported project)".

The local folder `data/bronze|silver|gold` is an exact mirror of these Lakehouse folders, so the notebooks run unchanged in both places.
