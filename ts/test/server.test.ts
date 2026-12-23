import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { Dispatcher } from "../src/router.js";
import { createDispatcherServer } from "../src/server.js";
import type { ModelSpec } from "../src/types.js";

const catalog: ModelSpec[] = [
  { id: "local/m", provider: "local", model: "m", name: "M", tier: 1, price: { input: 0, output: 0 }, context: 1000, maxOutput: 100, vision: false, tools: false, effort: [] },
];

async function statuses(enabled: boolean): Promise<Record<string, number>> {
  const dispatcher = new Dispatcher({ catalog, ledgerPath: null, providerConfigs: { local: { baseUrl: "http://127.0.0.1:1/v1", apiKeyEnv: null, enabled } } });
  const server = createDispatcherServer(dispatcher);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const { port } = server.address() as AddressInfo;
  const out: Record<string, number> = {};
  for (const path of ["/livez", "/readyz", "/health"]) out[path] = (await fetch(`http://127.0.0.1:${port}${path}`)).status;
  await new Promise((r) => server.close(r));
  return out;
}

test("probes bypass auth; readyz requires a usable model but livez does not", async () => {
  const before = process.env.DISPATCHER_API_KEY;
  process.env.DISPATCHER_API_KEY = "test-only";
  try {
    assert.deepEqual(await statuses(true), { "/livez": 200, "/readyz": 200, "/health": 401 });
    assert.deepEqual(await statuses(false), { "/livez": 200, "/readyz": 503, "/health": 401 });
  } finally {
    if (before === undefined) delete process.env.DISPATCHER_API_KEY;
    else process.env.DISPATCHER_API_KEY = before;
  }
});

test("dry run ignores missing keys but not disabled providers", () => {
  const model = (provider: string): ModelSpec => ({ ...catalog[0], id: `${provider}/m`, provider });
  const baseUrl = "http://127.0.0.1:1/v1";
  const d = new Dispatcher({
    ledgerPath: null, assumeAllProviders: true, catalog: [model("keyed"), model("off")],
    providerConfigs: { keyed: { baseUrl, apiKeyEnv: "DISPATCHER_TEST_UNSET_KEY" }, off: { baseUrl, enabled: false } },
  });
  assert.deepEqual(d.available().map((m) => m.id), ["keyed/m"]);
});
