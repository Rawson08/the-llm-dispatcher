#!/usr/bin/env node
import { loadEnv } from "./env.js";
import { Dispatcher } from "./router.js";
import { startServer } from "./server.js";
import { summarize } from "./types.js";

loadEnv();

const [cmd = "help", ...rest] = process.argv.slice(2);

async function main() {
  switch (cmd) {
    case "serve": {
      const port = flag(rest, "--port");
      const server = startServer(new Dispatcher({ assumeAllProviders: rest.includes("--dry-run") }), port ? Number(port) : undefined);
      // Containers run this as PID 1, where SIGTERM is ignored unless handled. Let in-flight replies finish.
      for (const signal of ["SIGTERM", "SIGINT"] as const) process.once(signal, () => server.close(() => process.exit(0)));
      return;
    }
    case "route": {
      const text = rest.filter((a) => !a.startsWith("--")).join(" ");
      if (!text) return usage("route needs a prompt");
      let f = new Dispatcher({ ledgerPath: null });
      if (f.available().length === 0) {
        console.error("(no provider keys configured; dry run against the full catalog)");
        f = new Dispatcher({ ledgerPath: null, assumeAllProviders: true });
      }
      const d = await f.route({ model: "auto", messages: [{ role: "user", content: text }] });
      const s = summarize(d);
      if (rest.includes("--json")) return console.log(JSON.stringify({ ...s, candidates: d.candidates }, null, 2));
      console.log(`model    : ${s.model}${s.effort ? `  (effort: ${s.effort})` : ""}`);
      console.log(`task     : ${s.task}  tier ${s.tier}  difficulty ${s.difficulty}/4  reasoning ${s.reasoning}/3  stakes ${s.stakes}`);
      console.log(`source   : ${s.source}${d.judgment.error ? `  (${d.judgment.error})` : ""}  in ${d.judgment.latencyMs} ms`);
      console.log(`est cost : $${s.estimated_cost_usd}  vs baseline ${s.baseline_model} $${s.baseline_cost_usd}  (saves ~$${s.estimated_savings_usd})`);
      console.log("why      :");
      for (const r of d.rationale) console.log(`  - ${r}`);
      if (d.candidates.length) {
        console.log("ranked   :");
        for (const c of d.candidates) console.log(`  ${c.id.padEnd(34)} tier ${c.effectiveTier}  ~$${c.estimatedCost.toFixed(6)}`);
      }
      return;
    }
    case "models": {
      const f = new Dispatcher({ ledgerPath: null });
      const avail = new Set(f.available().map((m) => m.id));
      for (const m of f.catalog) {
        console.log(
          `${avail.has(m.id) ? "✔" : "·"} ${m.id.padEnd(34)} tier ${m.tier}  $${m.price.input}/$${m.price.output} per M  ${m.effort.length ? `effort ${m.effort.join(",")}` : "no effort"}`,
        );
      }
      console.log("\n✔ = provider key present");
      return;
    }
    case "stats": {
      const f = new Dispatcher();
      console.log(JSON.stringify(f.ledger.stats(), null, 2));
      return;
    }
    case "claude": {
      const { runClaude } = await import("./wrappers/claude.js");
      process.exitCode = await runClaude(rest);
      return;
    }
    case "codex": {
      const { runCodex } = await import("./wrappers/codex.js");
      process.exitCode = await runCodex(rest);
      return;
    }
    case "statusline": {
      const { statusline } = await import("./wrappers/statusline.js");
      return statusline();
    }
    default:
      return usage();
  }
}

function flag(args: string[], name: string): string | undefined {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
}

function usage(msg?: string) {
  if (msg) console.error(`error: ${msg}\n`);
  console.log(`the-llm-dispatcher — an LLM router: Jev (TypeSafe System One) decides which model and how much reasoning effort each request deserves

  API proxy (needs provider API keys):
    llm-dispatcher serve [--port 8787]        start the OpenAI-compatible proxy
                         [--dry-run]          decide over the whole catalog without provider keys (/v1/route)
    llm-dispatcher route "<prompt>" [--json]  dry run: show the decision for a prompt
    llm-dispatcher models                     list the catalog and which providers are usable
    llm-dispatcher stats                      cost ledger totals

  CLI wrappers (use the CLI's own login, no API key; see README restrictions):
    llm-dispatcher claude [claude args...]    Claude Code with a Jev-chosen Claude model per turn
    llm-dispatcher codex  [codex args...]     Codex CLI with a Jev-chosen model per turn

Keys are read from .env (TYPESAFE_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY, OPENROUTER_API_KEY).
Local models: declare an OpenAI-compatible endpoint under "providers" in models.json.`);
  if (msg) process.exit(2);
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : err);
  process.exit(1);
});
