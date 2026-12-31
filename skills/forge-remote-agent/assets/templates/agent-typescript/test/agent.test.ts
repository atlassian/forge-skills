import assert from "node:assert/strict";
import { mkdtempSync, readFileSync } from "node:fs";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, describe, it } from "node:test";
import { createLocalJWKSet, exportJWK, generateKeyPair, SignJWT } from "jose";
import type { Settings } from "../src/config.ts";
import { createAgentServer } from "../src/server.ts";

const APP_ID = "11111111-2222-3333-4444-555555555555";

const settings = (o: Partial<Settings> = {}): Settings => ({
  authMode: "none", forgeAppId: APP_ID, jwksUrl: "https://jwks.invalid/keys", port: 0,
  dataDir: mkdtempSync(join(tmpdir(), "agent-")), agentName: "Test Agent", readWorkItem: false,
  tenantSetupRequired: false, demoDelayMs: 50, ...o,
});

async function start(s: Settings, keys?: any) {
  const server = createAgentServer(s, keys);
  await new Promise<void>((r) => server.listen(0, r));
  return { server, url: `http://127.0.0.1:${(server.address() as AddressInfo).port}` };
}

const rpc = (method: string, params: unknown) => ({ jsonrpc: "2.0", id: "1", method, params });
const assignment = (description = "Fix it") => ({ message: { role: "ROLE_USER", messageId: "m1", parts: [
  { text: "You have been assigned to a work item." },
  { data: { userAccountId: "u1", agentAccountId: "a1", invocationType: "ISSUE_ASSIGNMENT",
            issue: { id: "100", fields: { key: "AW-1", summary: "Checkout", description } } } },
] } });
const chat = (text: string, contextId?: string) => ({ message: { role: "ROLE_USER", messageId: "m2", parts: [{ text }], ...(contextId ? { contextId } : {}) } });

async function call(url: string, body: unknown, headers: Record<string, string> = {}) {
  const res = await fetch(`${url}/a2a/json-rpc`, { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) });
  return { status: res.status, body: res.status === 200 ? await res.json() : undefined } as { status: number; body: any };
}

async function poll(url: string, id: string, until: string[], headers = {}) {
  for (let i = 0; i < 200; i++) {
    const t = (await call(url, rpc("GetTask", { id }), headers)).body.result;
    if (until.includes(t.status.state)) return t;
    await new Promise((r) => setTimeout(r, 20));
  }
  throw new Error(`never reached ${until}`);
}

describe("A2A contract (AUTH_MODE=none)", () => {
  let ctx: Awaited<ReturnType<typeof start>>;
  before(async () => { ctx = await start(settings()); });
  after(() => ctx.server.close());

  it("returns WORKING then completes on poll", async () => {
    const t = (await call(ctx.url, rpc("SendMessage", assignment()))).body.result.task;
    assert.equal(t.status.state, "TASK_STATE_WORKING");
    const done = await poll(ctx.url, t.id, ["TASK_STATE_COMPLETED"]);
    assert.equal(done.status.message.role, "ROLE_AGENT");
    assert.match(done.status.message.parts[0].text, /AW-1/);
  });

  it("asks for input, follow-up continues the same task", async () => {
    const t = (await call(ctx.url, rpc("SendMessage", assignment("")))).body.result.task;
    await poll(ctx.url, t.id, ["TASK_STATE_INPUT_REQUIRED"]);
    const f = (await call(ctx.url, rpc("SendMessage", chat("Summarize it", t.contextId)))).body.result.task;
    assert.equal(f.id, t.id);
    const done = await poll(ctx.url, t.id, ["TASK_STATE_COMPLETED"]);
    assert.match(done.status.message.parts[0].text, /Summarize it/);
  });

  it("cancels, then refuses a second cancel with -32002", async () => {
    const t = (await call(ctx.url, rpc("SendMessage", assignment()))).body.result.task;
    assert.equal((await call(ctx.url, rpc("CancelTask", { id: t.id }))).body.result.status.state, "TASK_STATE_CANCELED");
    assert.equal((await call(ctx.url, rpc("CancelTask", { id: t.id }))).body.error.code, -32002);
  });

  it("unknown task is -32001 with ErrorInfo", async () => {
    const err = (await call(ctx.url, rpc("GetTask", { id: "nope" }))).body.error;
    assert.equal(err.code, -32001);
    assert.equal(err.data[0].reason, "TASK_NOT_FOUND");
  });

  it("streams task first and ends on a COMPLETED statusUpdate", async () => {
    const res = await fetch(`${ctx.url}/a2a/json-rpc`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(rpc("SendStreamingMessage", assignment())) });
    assert.match(res.headers.get("content-type") ?? "", /text\/event-stream/);
    const events = (await res.text()).split("\n").filter((l) => l.startsWith("data: ")).map((l) => JSON.parse(l.slice(6)).result);
    assert.ok(events[0].task);
    assert.equal(events.at(-1).statusUpdate.status.state, "TASK_STATE_COMPLETED");
  });
});

describe("Forge Invocation Token", () => {
  let ctx: Awaited<ReturnType<typeof start>>;
  let privateKey: CryptoKey;
  let dataDir: string;
  const sign = (o: { aud?: string; iss?: string; exp?: string; installation?: string; appId?: string } = {}) =>
    new SignJWT({ principal: "u1", app: { id: `ari:cloud:ecosystem::app/${o.appId ?? APP_ID}`, installationId: o.installation ?? "inst-1", environment: { type: "DEVELOPMENT" } }, context: { cloudId: "c1" } })
      .setProtectedHeader({ alg: "RS256", kid: "test" })
      .setIssuer(o.iss ?? "forge/invocation-token")
      .setAudience(o.aud ?? `ari:cloud:ecosystem::app/${APP_ID}`)
      .setIssuedAt()
      .setExpirationTime(o.exp ?? "5m")
      .sign(privateKey)
      .then((t) => ({ Authorization: `Bearer ${t}` }));

  before(async () => {
    const pair = await generateKeyPair("RS256");
    privateKey = pair.privateKey as CryptoKey;
    const jwk = { ...(await exportJWK(pair.publicKey)), kid: "test", alg: "RS256" };
    const s = settings({ authMode: "fit" });
    dataDir = s.dataDir;
    ctx = await start(s, createLocalJWKSet({ keys: [jwk] }));
  });
  after(() => ctx.server.close());

  it("rejects missing, wrong-audience, wrong-issuer and expired tokens", async () => {
    const body = rpc("SendMessage", chat("hi"));
    assert.equal((await call(ctx.url, body)).status, 401);
    assert.equal((await call(ctx.url, body, await sign({ aud: "ari:cloud:ecosystem::app/other" }))).status, 401);
    assert.equal((await call(ctx.url, body, await sign({ iss: "someone-else" }))).status, 401);
    assert.equal((await call(ctx.url, body, await sign({ exp: "-2m" }))).status, 401);
    assert.equal((await call(ctx.url, body, await sign({ appId: "other-app" }))).status, 401);
  });

  it("accepts a valid token and isolates tasks per installation", async () => {
    const ok = await call(ctx.url, rpc("SendMessage", chat("hi")), await sign());
    assert.equal(ok.status, 200);
    const id = ok.body.result.task.id;
    assert.equal((await call(ctx.url, rpc("GetTask", { id }), await sign())).body.result.id, id);
    assert.equal((await call(ctx.url, rpc("GetTask", { id }), await sign({ installation: "inst-2" }))).body.error.code, -32001);
  });

  it("records lifecycle events only with a valid token", async () => {
    const event = { eventType: "avi:forge:installed:app", id: "inst-1", context: "ari:cloud:jira::site/c1", environment: { id: "env-1" } };
    const post = (h: Record<string, string>) => fetch(`${ctx.url}/atlassian/lifecycle`, { method: "POST", headers: { "content-type": "application/json", ...h }, body: JSON.stringify(event) });
    assert.equal((await post({})).status, 401);
    assert.equal((await post(await sign())).status, 200);
    assert.equal(JSON.parse(readFileSync(join(dataDir, "installations.json"), "utf8")).c1.installationId, "inst-1");
  });
});
