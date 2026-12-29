# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: raw SEC JSON as Delta tables
# MAGIC One row per company file, stored exactly as SEC sent it. Upload the two folders from
# MAGIC `pipelines/raw/` (`companyfacts` and `submissions`) to the volume first.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "filingiq")
catalog, schema = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {catalog}.{schema}.raw")
volume = f"/Volumes/{catalog}/{schema}/raw"

# COMMAND ----------

from pyspark.sql import functions as F

for source in ("companyfacts", "submissions"):
    raw = (
        spark.read.text(f"{volume}/{source}/*.json", wholetext=True)
        .select(
            F.regexp_extract("_metadata.file_name", r"CIK0*(\d+)", 1).cast("bigint").alias("cik"),
            F.col("_metadata.file_name").alias("file_name"),
            F.current_timestamp().alias("ingested_at"),
            F.col("value").alias("raw_json"),
        )
    )
    table = f"{catalog}.{schema}.bronze_{source}"
    raw.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    print(table, spark.table(table).count(), "rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 10-K documents
# MAGIC Raw filing HTML, one row per document. Needs the `filings` folder from `pipelines/raw/`
# MAGIC (the `.htm` files and `manifest.json`) in the volume.

# COMMAND ----------

manifest = spark.read.option("multiLine", True).json(f"{volume}/filings/manifest.json").select(
    "cik", "ticker", "fiscal_year", "accession_number", "url", F.col("file").alias("file_name"), "exhibit_file"
)
html = spark.read.text(f"{volume}/filings/*.htm", wholetext=True).select(
    F.col("_metadata.file_name").alias("file_name"),
    F.current_timestamp().alias("ingested_at"),
    F.col("value").alias("raw_html"),
)
table = f"{catalog}.{schema}.bronze_filings"
# IBM's MD&A is in a second document of the same filing (Exhibit 13)
exhibits = html.select(F.col("file_name").alias("exhibit_file"), F.col("raw_html").alias("exhibit_html"))
manifest.join(html, "file_name").join(exhibits, "exhibit_file", "left").write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
print(table, spark.table(table).count(), "rows")

# COMMAND ----------

files = spark.table(f"{catalog}.{schema}.bronze_companyfacts").count()
assert files == 10, f"Expected 10 companyfacts files, found {files}"
