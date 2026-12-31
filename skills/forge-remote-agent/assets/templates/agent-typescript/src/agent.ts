// The agent's own logic. Replace `handle` with yours; keep the Emitter contract.
// Report progress with emit.working, end with emit.completed / emit.failed, or pause with
// emit.inputRequired / emit.authRequired. Text is shown in Jira and may use Markdown.
import { setTimeout as sleep } from "node:timers/promises";
import type { Invocation } from "./auth.ts";
import type { Settings } from "./config.ts";
import { readStatus } from "./jira.ts";

export interface Turn {
  texts: string[];
  data: Record<string, any>;
  invocation: Invocation;
  settings: Settings;
  signal: AbortSignal;
}

export interface Emitter {
  working(text: string): void;
  inputRequired(text: string): void;
  authRequired(text: string): void;
  completed(text: string): void;
  failed(text: string): void;
}

export async function handle(turn: Turn, emit: Emitter): Promise<void> {
  const issue = turn.data.issue ?? {};
  const fields = issue.fields ?? {};
  const key: string | undefined = fields.key;
  const invocationType = turn.data.invocationType ?? "Rovo chat";
  const latest = turn.texts.at(-1) ?? "";

  emit.working(key ? `Looking at ${key}…` : "Working on it…");

  if (invocationType === "ISSUE_ASSIGNMENT" && key && !(fields.description ?? "").trim() && turn.texts.length === 1) {
    emit.inputRequired(`${key} has no description. What would you like me to do with it?`);
    return;
  }

  await sleep(turn.settings.demoDelayMs, undefined, { signal: turn.signal });

  const lines = [`**${turn.settings.agentName}** got your request.`, "", `- Invoked by: \`${invocationType}\``];
  if (key) {
    lines.push(`- Work item: ${key}, ${fields.summary ?? ""}`);
    if (turn.settings.readWorkItem)
      lines.push(`- Status read with your permissions: ${await readStatus(turn.invocation, issue.id ?? key)}`);
  }
  if (turn.data.comment) lines.push(`- Your comment: ${turn.data.comment.body ?? ""}`);
  if (turn.data.automation?.prompt) lines.push(`- Automation prompt: ${turn.data.automation.prompt}`);
  if (turn.texts.length > 1) lines.push(`- Your follow-up: ${latest}`);
  else if (!key) lines.push(`- You said: ${latest}`);
  lines.push("", "Replace `src/agent.ts` with your agent's logic.");
  emit.completed(lines.join("\n"));
}
