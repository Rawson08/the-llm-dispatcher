/**
 * Runs analytics/eval-set.json through the router and records each decision next to the
 * expected answer. Decision only: Jev is called, no model is. Every catalog model is treated
 * as available, except those of disabled providers (free local models would hide the real costs). The output holds prompt ids, never prompt text.
 *
 *   npx tsx examples/route-eval.ts [--limit N]
 */
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { loadCatalogFile } from "../src/catalog.js";
import { loadEnv } from "../src/env.js";
import { Dispatcher } from "../src/router.js";
import { summarize } from "../src/types.js";

interface EvalCase { id: string; expected_tier: number; expected_task: string; prompt: string }

loadEnv();
const path = (name: string) => fileURLToPath(new URL(`../../analytics/${name}`, import.meta.url));
const at = process.argv.indexOf("--limit");
const cases = (JSON.parse(readFileSync(path("eval-set.json"), "utf8")) as EvalCase[]).slice(0, at > 0 ? Number(process.argv[at + 1]) : undefined);
const { providers, models } = loadCatalogFile();
const catalog = models.filter((m) => providers[m.provider].enabled !== false);
const dispatcher = new Dispatcher({ catalog, providerConfigs: providers, ledgerPath: null, assumeAllProviders: true });

const rows: object[] = new Array(cases.length);
let next = 0;
async function worker() {
  for (let i = next++; i < cases.length; i = next++) {
    const c = cases[i];
    const d = await dispatcher.route({ model: "auto", messages: [{ role: "user", content: c.prompt }] });
    const s = summarize(d);
    rows[i] = {
      id: c.id, ts: new Date().toISOString(), source: s.source,
      expected_tier: c.expected_tier, actual_tier: s.tier,
      expected_task: c.expected_task, actual_task: s.task,
      model: s.model, effort: s.effort ?? null,
      difficulty: s.difficulty, reasoning: s.reasoning, stakes: s.stakes,
      task_confidence: s.confidence.task, difficulty_confidence: s.confidence.difficulty,
      estimated_cost_usd: d.estimate.cost, baseline_model: s.baseline_model, baseline_cost_usd: d.estimate.baselineCost,
      decision_ms: d.judgment.latencyMs,
    };
  }
}
await Promise.all(Array.from({ length: 4 }, worker));

writeFileSync(path("routing-eval.jsonl"), rows.map((r) => JSON.stringify(r)).join("\n") + "\n");
const fallbacks = rows.filter((r) => (r as { source: string }).source !== "jev").length;
console.log(`${rows.length} decisions written to analytics/routing-eval.jsonl`);
if (fallbacks) console.error(`WARNING: ${fallbacks} used the fallback because Jev was unavailable; do not report accuracy from this run`);
