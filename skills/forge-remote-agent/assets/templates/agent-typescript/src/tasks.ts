// In-memory A2A task store (A2A 1.0 JSON). Tasks are lost on restart; use durable storage in production.
import { randomUUID } from "node:crypto";

export const TERMINAL = new Set(["TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"]);
export const INTERRUPTED = new Set(["TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED"]);
const ACTIVE = new Set(["TASK_STATE_SUBMITTED", "TASK_STATE_WORKING", "TASK_STATE_UNSPECIFIED"]);

export type StatusEvent = { taskId: string; contextId: string; status: Status };
type Status = { state: string; timestamp: string; message?: Record<string, unknown> };
type Listener = (e: StatusEvent) => void;

export class TaskRecord {
  readonly id = randomUUID();
  state = "TASK_STATE_SUBMITTED";
  message?: Record<string, unknown>;
  timestamp = new Date().toISOString();
  inputs: string[][] = [];
  data: Record<string, any> = {};
  listeners = new Set<Listener>();
  abort?: AbortController;

  constructor(readonly contextId: string, readonly owner: string | undefined) {}

  get isTerminal() { return TERMINAL.has(this.state); }
  get isOpen() { return ACTIVE.has(this.state) || INTERRUPTED.has(this.state); }

  status(): Status {
    return { state: this.state, timestamp: this.timestamp, ...(this.message ? { message: this.message } : {}) };
  }

  snapshot() {
    return { id: this.id, contextId: this.contextId, status: this.status() };
  }

  agentMessage(text: string) {
    return { messageId: randomUUID(), role: "ROLE_AGENT", parts: [{ text }], taskId: this.id, contextId: this.contextId };
  }
}

export class TaskStore {
  private tasks = new Map<string, TaskRecord>();
  private byContext = new Map<string, string[]>();

  get(id: string, owner: string | undefined) {
    const t = this.tasks.get(id);
    return t && t.owner === owner ? t : undefined;
  }

  openTaskInContext(contextId: string, owner: string | undefined) {
    for (const id of [...(this.byContext.get(contextId) ?? [])].reverse()) {
      const t = this.tasks.get(id)!;
      if (t.owner === owner && t.isOpen) return t;
    }
    return undefined;
  }

  contextOwnerMatches(contextId: string, owner: string | undefined) {
    return (this.byContext.get(contextId) ?? []).every((id) => this.tasks.get(id)!.owner === owner);
  }

  create(contextId: string | undefined, owner: string | undefined) {
    const t = new TaskRecord(contextId ?? randomUUID(), owner);
    this.tasks.set(t.id, t);
    this.byContext.set(t.contextId, [...(this.byContext.get(t.contextId) ?? []), t.id]);
    return t;
  }

  setState(t: TaskRecord, state: string, text?: string) {
    if (t.isTerminal) return;
    t.state = state;
    t.timestamp = new Date().toISOString();
    t.message = text ? t.agentMessage(text) : undefined;
    console.info(`task ${t.id} -> ${state}: ${(text ?? "").split("\n")[0].slice(0, 80)}`);
    const event = { taskId: t.id, contextId: t.contextId, status: t.status() };
    for (const l of t.listeners) l(event);
  }
}
