# Databricks notebook source
# MAGIC %md
# MAGIC # the-llm-dispatcher: routing analysis
# MAGIC 1. Run the next cell. It creates a volume named `dispatcher`.
# MAGIC 2. Upload `routing-eval.jsonl` and `dispatcher-ledger.jsonl` to that volume (**Catalog > workspace > default > dispatcher > Upload to this volume**).
# MAGIC 3. Run the remaining cells.
# MAGIC
# MAGIC `routing_eval` holds router decisions on a labeled prompt set; its costs are **estimates**.
# MAGIC `ledger` mixes three kinds of rows, so never add up its costs without filtering:
# MAGIC - **measured**: `upstreamMs > 0` and no error; token counts reported by the provider
# MAGIC - **estimated**: `upstreamMs = 0`; logged by the CLI wrappers before the turn runs
# MAGIC - **failed**: `error` is set; the small cost shown is an estimate
# MAGIC
# MAGIC Neither file contains prompt text.

# COMMAND ----------

spark.sql("CREATE VOLUME IF NOT EXISTS workspace.default.dispatcher")
VOLUME = "/Volumes/workspace/default/dispatcher"

# COMMAND ----------

eval_schema = """id STRING, ts TIMESTAMP, source STRING, expected_tier INT, actual_tier INT,
  expected_task STRING, actual_task STRING, model STRING, effort STRING,
  difficulty DOUBLE, reasoning DOUBLE, stakes DOUBLE, task_confidence DOUBLE, difficulty_confidence DOUBLE,
  estimated_cost_usd DOUBLE, baseline_model STRING, baseline_cost_usd DOUBLE, decision_ms DOUBLE"""
ledger_schema = """ts TIMESTAMP, model STRING, provider STRING, effort STRING, tier INT, task STRING, source STRING,
  inputTokens BIGINT, outputTokens BIGINT, costUsd DOUBLE, baselineModel STRING, baselineCostUsd DOUBLE,
  jevInputTokens BIGINT, jevCostUsd DOUBLE, decisionMs DOUBLE, upstreamMs DOUBLE, stream BOOLEAN, error STRING"""

for table, file, schema in [
    ("routing_eval", "routing-eval.jsonl", eval_schema),
    ("ledger", "dispatcher-ledger.jsonl", ledger_schema),
]:
    df = spark.read.schema(schema).json(f"{VOLUME}/{file}")
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"workspace.default.{table}")
    print(table, spark.table(f"workspace.default.{table}").count(), "rows")

# COMMAND ----------

# MAGIC %md ## Routing accuracy
# MAGIC **Under-routed** means a weaker tier than the label (a quality risk). **Over-routed** means a stronger one (wasted money).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT count(*) AS prompts,
# MAGIC        round(100 * avg(CASE WHEN actual_tier = expected_tier THEN 1 ELSE 0 END), 1) AS tier_accuracy_pct,
# MAGIC        round(100 * avg(CASE WHEN actual_tier < expected_tier THEN 1 ELSE 0 END), 1) AS under_routed_pct,
# MAGIC        round(100 * avg(CASE WHEN actual_tier > expected_tier THEN 1 ELSE 0 END), 1) AS over_routed_pct,
# MAGIC        round(100 * avg(CASE WHEN actual_task = expected_task THEN 1 ELSE 0 END), 1) AS task_accuracy_pct
# MAGIC FROM workspace.default.routing_eval WHERE source = 'jev'

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT expected_tier,
# MAGIC        count_if(actual_tier = 1) AS routed_tier_1,
# MAGIC        count_if(actual_tier = 2) AS routed_tier_2,
# MAGIC        count_if(actual_tier = 3) AS routed_tier_3
# MAGIC FROM workspace.default.routing_eval WHERE source = 'jev'
# MAGIC GROUP BY expected_tier ORDER BY expected_tier

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Every miss, so each one can be judged as a router mistake or a debatable label.
# MAGIC SELECT id, expected_tier, actual_tier, expected_task, actual_task, difficulty, reasoning, stakes, difficulty_confidence, model
# MAGIC FROM workspace.default.routing_eval
# MAGIC WHERE source = 'jev' AND (actual_tier <> expected_tier OR actual_task <> expected_task)
# MAGIC ORDER BY actual_tier - expected_tier, id

# COMMAND ----------

# MAGIC %md ## Cost per model

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Estimated, from the labeled prompt set.
# MAGIC SELECT model, count(*) AS prompts,
# MAGIC        round(sum(estimated_cost_usd), 5) AS est_cost_usd,
# MAGIC        round(sum(baseline_cost_usd), 5) AS est_baseline_usd,
# MAGIC        round(100 * (1 - sum(estimated_cost_usd) / sum(baseline_cost_usd)), 1) AS est_savings_pct
# MAGIC FROM workspace.default.routing_eval WHERE source = 'jev'
# MAGIC GROUP BY model ORDER BY est_cost_usd DESC

# COMMAND ----------

# MAGIC %sql
# MAGIC -- From the dispatcher's ledger. Only the "measured" rows are actual cost.
# MAGIC SELECT CASE WHEN error IS NOT NULL THEN 'failed' WHEN upstreamMs > 0 THEN 'measured' ELSE 'estimated' END AS kind,
# MAGIC        model, count(*) AS requests,
# MAGIC        sum(inputTokens) AS input_tokens, sum(outputTokens) AS output_tokens,
# MAGIC        round(sum(costUsd), 6) AS cost_usd, round(sum(jevCostUsd), 6) AS routing_cost_usd,
# MAGIC        round(sum(baselineCostUsd), 6) AS baseline_usd, round(median(upstreamMs)) AS median_ms
# MAGIC FROM workspace.default.ledger
# MAGIC GROUP BY ALL ORDER BY kind, cost_usd DESC
