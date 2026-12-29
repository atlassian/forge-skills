// Installation records from Forge lifecycle events, kept in a JSON file.
// `npm run configure -- <cloudId>` marks a site as set up when TENANT_SETUP_REQUIRED=true.
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";

type Rec = Record<string, any>;

export class Installations {
  private path: string;
  constructor(dataDir: string) {
    this.path = join(dataDir, "installations.json");
  }

  private read(): Record<string, Rec> {
    return existsSync(this.path) ? JSON.parse(readFileSync(this.path, "utf8")) : {};
  }

  private write(records: Record<string, Rec>) {
    mkdirSync(join(this.path, ".."), { recursive: true });
    writeFileSync(`${this.path}.tmp`, JSON.stringify(records, null, 2));
    renameSync(`${this.path}.tmp`, this.path);
  }

  recordEvent(event: Rec): Rec {
    const context: string = event.context ?? "";
    const cloudId = context.startsWith("ari:cloud:") ? context.split("/").at(-1)! : context;
    const records = this.read();
    const rec = {
      configured: false,
      ...records[cloudId],
      cloudId,
      installationId: event.id,
      environmentId: event.environment?.id,
      appVersion: event.app?.version,
      installerAccountId: event.installerAccountId,
      lastEvent: event.eventType,
    };
    records[cloudId] = rec;
    this.write(records);
    return rec;
  }

  isConfigured(cloudId?: string) {
    return Boolean(cloudId && this.read()[cloudId]?.configured);
  }

  configure(cloudId: string) {
    const records = this.read();
    records[cloudId] = { ...records[cloudId], cloudId, configured: true };
    this.write(records);
  }
}
