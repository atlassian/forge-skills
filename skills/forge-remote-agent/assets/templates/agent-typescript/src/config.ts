import { existsSync, readFileSync } from "node:fs";

export interface Settings {
  authMode: "fit" | "none";
  forgeAppId: string;
  jwksUrl: string;
  port: number;
  dataDir: string;
  agentName: string;
  readWorkItem: boolean;
  tenantSetupRequired: boolean;
  demoDelayMs: number;
}

export const appAri = (s: Settings) => `ari:cloud:ecosystem::app/${s.forgeAppId}`;

function loadDotenv(path: string): void {
  if (!existsSync(path)) return;
  for (const raw of readFileSync(path, "utf8").split("\n")) {
    const line = raw.trim();
    if (!line || line.startsWith("#") || !line.includes("=")) continue;
    const i = line.indexOf("=");
    const key = line.slice(0, i).trim();
    if (process.env[key] === undefined) process.env[key] = line.slice(i + 1).trim();
  }
}

const bool = (v: string | undefined, d: boolean) =>
  v === undefined ? d : ["1", "true", "yes", "on"].includes(v.trim().toLowerCase());

export function loadSettings(): Settings {
  loadDotenv(process.env.AGENT_ENV_FILE ?? ".env");
  const authMode = (process.env.AUTH_MODE ?? "fit").trim().toLowerCase();
  if (authMode !== "fit" && authMode !== "none") throw new Error("AUTH_MODE must be 'fit' or 'none'");
  const forgeAppId = (process.env.FORGE_APP_ID ?? "").trim().replace("ari:cloud:ecosystem::app/", "");
  if (authMode === "fit" && !forgeAppId)
    throw new Error("AUTH_MODE=fit needs FORGE_APP_ID (the UUID in forge-app/manifest.yml app.id)");
  return {
    authMode,
    forgeAppId,
    jwksUrl: process.env.FORGE_JWKS_URL ?? "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json",
    port: Number(process.env.PORT ?? 8080),
    dataDir: process.env.DATA_DIR ?? "./data",
    agentName: process.env.AGENT_NAME ?? "Remote agent",
    readWorkItem: bool(process.env.READ_WORK_ITEM, true),
    tenantSetupRequired: bool(process.env.TENANT_SETUP_REQUIRED, false),
    demoDelayMs: Math.round(Number(process.env.DEMO_DELAY_SECONDS ?? 2) * 1000),
  };
}
