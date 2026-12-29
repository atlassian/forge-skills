import { loadSettings } from "./config.ts";
import { Installations } from "./installations.ts";
import { createAgentServer } from "./server.ts";

const settings = loadSettings();
const [cmd, arg] = process.argv.slice(2);
if (cmd === "configure") {
  if (!arg) throw new Error("usage: npm run configure -- <cloudId>");
  new Installations(settings.dataDir).configure(arg);
  console.info(`${arg} marked as configured`);
} else {
  // Unauthenticated mode listens on loopback only, so nobody on the LAN can act as Jira during local tests.
  const host = settings.authMode === "none" ? "127.0.0.1" : "0.0.0.0";
  createAgentServer(settings).listen(settings.port, host, () => console.info(`agent listening on ${host}:${settings.port} (AUTH_MODE=${settings.authMode})`));
}
