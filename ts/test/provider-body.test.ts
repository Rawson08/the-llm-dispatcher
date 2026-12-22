import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { customProvider } from "../src/providers/openai-compatible.js";
import type { ModelSpec } from "../src/types.js";

test("custom provider sends only OpenAI fields and renames max_tokens", async () => {
  let sent: Record<string, unknown> = {};
  const server = createServer(async (req, res) => {
    let raw = "";
    for await (const c of req) raw += c;
    sent = JSON.parse(raw);
    res.end("{}");
  });
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const provider = customProvider("foundry", { baseUrl: `http://127.0.0.1:${(server.address() as AddressInfo).port}/v1`, useMaxCompletionTokens: true });
  const spec = { id: "foundry/m", provider: "foundry", model: "m", effort: ["low"] } as unknown as ModelSpec;
  await provider.complete({ model: "auto", max_tokens: 200, messages: [{ role: "user", content: "hi" }], dispatcher_options: { min_tier: 1 } }, spec, "low");
  await new Promise((r) => server.close(r));
  assert.deepEqual(Object.keys(sent).sort(), ["max_completion_tokens", "messages", "model", "reasoning_effort", "stream"]);
});
