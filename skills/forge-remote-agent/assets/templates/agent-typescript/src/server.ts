import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { JWTVerifyGetKey } from "jose";
import { A2AHandler, RpcError, rpcError, rpcResult, STREAMING_METHODS } from "./a2a.ts";
import { AuthError, FitVerifier, logFields } from "./auth.ts";
import type { Settings } from "./config.ts";
import { Installations } from "./installations.ts";
import { TaskStore } from "./tasks.ts";

const MAX_BODY = 1_000_000;

async function readBody(req: IncomingMessage): Promise<string> {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_BODY) throw new Error("body too large");
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

const json = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { "Content-Type": "application/json" }).end(JSON.stringify(body));
};

export function createAgentServer(settings: Settings, keys?: JWTVerifyGetKey): Server {
  if (settings.authMode === "none") console.warn("AUTH_MODE=none: requests are NOT authenticated. Use only for local tests.");
  const verifier = new FitVerifier(settings, keys);
  const installations = new Installations(settings.dataDir);
  const handler = new A2AHandler(settings, new TaskStore(), installations);

  const authenticate = async (req: IncomingMessage) => {
    try {
      return await verifier.verify(req.headers);
    } catch (err) {
      if (!(err instanceof AuthError)) throw err;
      console.warn(`rejected ${req.method} ${req.url}: ${err.message}`);
      return undefined;
    }
  };

  return createServer(async (req, res) => {
    try {
      const path = new URL(req.url ?? "/", "http://localhost").pathname;
      if (req.method === "GET" && path === "/healthz") return json(res, 200, { ok: true, authMode: settings.authMode });

      if (req.method === "POST" && path === "/atlassian/lifecycle") {
        const inv = await authenticate(req);
        if (!inv) return json(res, 401, { error: "unauthorized" });
        const rec = installations.recordEvent(JSON.parse(await readBody(req)));
        console.info(`lifecycle ${rec.lastEvent} cloudId=${rec.cloudId} installationId=${rec.installationId}`);
        return json(res, 200, { ok: true });
      }

      if (req.method !== "POST" || path !== "/a2a/json-rpc") return json(res, 404, { error: "not found" });
      const inv = await authenticate(req);
      if (!inv) return json(res, 401, { error: "unauthorized" });

      let body: any;
      try {
        body = JSON.parse(await readBody(req));
      } catch {
        return json(res, 200, rpcError(null, new RpcError(-32700, "Parse error")));
      }
      const id = body?.id ?? null;
      if (body?.jsonrpc !== "2.0" || typeof body?.method !== "string")
        return json(res, 200, rpcError(id, new RpcError(-32600, "Invalid Request")));
      console.info(`rpc ${body.method} id=${id}`, logFields(inv));

      try {
        if (STREAMING_METHODS.has(body.method)) {
          const task = handler.openStream(body.method, body.params ?? {}, inv);
          res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive", "X-Accel-Buffering": "no" });
          for await (const chunk of handler.stream(id, task)) {
            if (res.destroyed) break;
            res.write(chunk);
          }
          return res.end();
        }
        return json(res, 200, rpcResult(id, await handler.call(body.method, body.params ?? {}, inv)));
      } catch (err) {
        if (err instanceof RpcError) return json(res, 200, rpcError(id, err));
        throw err;
      }
    } catch (err) {
      console.error("request failed", err);
      if (!res.headersSent) json(res, 500, { error: "internal error" });
      else res.end();
    }
  });
}
