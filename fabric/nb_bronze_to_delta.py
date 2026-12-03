# Fabric notebook: nb_bronze_to_delta  (workspace Olist-IDS-IrtazaAhmed, default lakehouse olist_lakehouse)
# Run by the Data pipeline pl_ingest_bronze (Notebook activity).
# Bronze ingest: every raw Olist CSV in Files/bronze -> Delta table bronze_<name>, with audit columns.
import re
from pyspark.sql import functions as F

src = "Files/bronze"
files = sorted(f.name for f in notebookutils.fs.ls(src) if f.name.endswith(".csv"))


def load(name):
    df = (spark.read.option("header", True).option("inferSchema", True)
          .option("multiLine", True).option("escape", chr(34))       # review comments contain quotes and newlines
          .csv(src + "/" + name))
    t = "bronze_" + re.sub(r"^olist_|_dataset$", "", name[:-4])     # olist_orders_dataset.csv -> bronze_orders
    df = df.withColumn("_ingested_at", F.current_timestamp()).withColumn("_source_file", F.lit(name))
    df.write.mode("overwrite").option("overwriteSchema", "true").format("delta").saveAsTable(t)
    return (t, spark.table(t).count(), len(df.columns))


result = [load(n) for n in files]
display(spark.createDataFrame(result, ["delta_table", "rows", "columns"]))
