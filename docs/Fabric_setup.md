# Landing Bronze in Microsoft Fabric (core-track ingest step)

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
