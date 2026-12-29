// JSON-RPC handler for the A2A 1.0 methods Jira calls:
// SendMessage, SendStreamingMessage, GetTask, SubscribeToTask, CancelTask.
import * as agent from "./agent.ts";
import type { Invocation } from "./auth.ts";
import type { Settings } from "./config.ts";
import type { Installations } from "./installations.ts";
import { INTERRUPTED, TERMINAL, type StatusEvent, type TaskRecord, type TaskStore } from "./tasks.ts";

export const STREAMING_METHODS = new Set(["SendStreamingMessage", "SubscribeToTask"]);

export class RpcError extends Error {
  constructor(readonly code: number, message: string, readonly reason?: string, readonly metadata: Record<string, string> = {}) {
    super(message);
  }
  toJSON() {
    return {
      code: this.code,
      message: this.message,
      ...(this.reason
        ? { data: [{ "@type": "type.googleapis.com/google.rpc.ErrorInfo", reason: this.reason, domain: "a2a-protocol.org", metadata: this.metadata }] }
        : {}),
    };
  }
}

export const rpcResult = (id: unknown, result: unknown) => ({ jsonrpc: "2.0", id, result });
export const rpcError = (id: unknown, err: RpcError) => ({ jsonrpc: "2.0", id, error: err.toJSON() });

function textsAndData(message: any): [string[], Record<string, any>] {
  const texts: string[] = [];
  const data: Record<string, any> = {};
  for (const part of message.parts ?? []) {
    if (typeof part.text === "string") texts.push(part.text);
    else if (part.data && typeof part.data === "object") Object.assign(data, part.data);
  }
  return [texts, data];
}

export class A2AHandler {
  constructor(private settings: Settings, private store: TaskStore, private installations: Installations) {}

  private owner = (inv: Invocation) => (inv.verified ? inv.installationId : undefined);

  private start(task: TaskRecord, inv: Invocation) {
    task.abort?.abort();
    const abort = new AbortController();
    task.abort = abort;
    const turn: agent.Turn = { texts: task.inputs.flat(), data: task.data, invocation: inv, settings: this.settings, signal: abort.signal };
    const set = (state: string) => (text: string) => { if (!abort.signal.aborted) this.store.setState(task, state, text); };
    const emit: agent.Emitter = {
      working: set("TASK_STATE_WORKING"),
      inputRequired: set("TASK_STATE_INPUT_REQUIRED"),
      authRequired: set("TASK_STATE_AUTH_REQUIRED"),
      completed: set("TASK_STATE_COMPLETED"),
      failed: set("TASK_STATE_FAILED"),
    };
    agent.handle(turn, emit).then(
      () => {
        if (!abort.signal.aborted && !task.isTerminal && !INTERRUPTED.has(task.state)) this.store.setState(task, "TASK_STATE_COMPLETED", "Done.");
      },
      (err) => {
        if (abort.signal.aborted) return;
        console.error(`agent logic failed for task ${task.id}`, err);
        this.store.setState(task, "TASK_STATE_FAILED", "Something went wrong while working on this. Please try again.");
      },
    );
  }

  private acceptMessage(params: any, inv: Invocation): TaskRecord {
    const message = params?.message;
    if (!message || !Array.isArray(message.parts) || message.parts.length === 0)
      throw new RpcError(-32602, "params.message with parts is required");
    const [texts, data] = textsAndData(message);
    const owner = this.owner(inv);
    const contextId: string | undefined = message.contextId;
    if (contextId && !this.store.contextOwnerMatches(contextId, owner)) throw new RpcError(-32602, "unknown contextId");

    let task = contextId ? this.store.openTaskInContext(contextId, owner) : undefined;
    if (!task) {
      task = this.store.create(contextId, owner);
      task.data = data;
    } else Object.assign(task.data, data);
    task.inputs.push(texts);
    console.info(`message accepted task=${task.id} context=${task.contextId} invocationType=${data.invocationType ?? "chat"} new_task=${task.inputs.length === 1}`);

    if (this.settings.tenantSetupRequired && !this.installations.isConfigured(inv.cloudId)) {
      this.store.setState(task, "TASK_STATE_AUTH_REQUIRED",
        `${this.settings.agentName} isn't set up for this site yet. Ask a Jira admin to finish its setup, then try again.`);
      return task;
    }
    this.store.setState(task, "TASK_STATE_WORKING", "Starting…");
    this.start(task, inv);
    return task;
  }

  private taskFor(params: any, inv: Invocation): TaskRecord {
    if (typeof params?.id !== "string") throw new RpcError(-32602, "params.id is required");
    const task = this.store.get(params.id, this.owner(inv));
    if (!task) throw new RpcError(-32001, "Task not found", "TASK_NOT_FOUND", { taskId: params.id });
    return task;
  }

  async call(method: string, params: any, inv: Invocation): Promise<unknown> {
    switch (method) {
      case "SendMessage":
        return { task: this.acceptMessage(params, inv).snapshot() };
      case "GetTask":
        return this.taskFor(params, inv).snapshot();
      case "CancelTask": {
        const task = this.taskFor(params, inv);
        if (task.isTerminal) throw new RpcError(-32002, "Task cannot be canceled", "TASK_NOT_CANCELABLE", { taskId: task.id });
        task.abort?.abort();
        this.store.setState(task, "TASK_STATE_CANCELED", "Canceled at your request.");
        return task.snapshot();
      }
      default:
        throw new RpcError(-32601, `Method not found: ${method}`);
    }
  }

  openStream(method: string, params: any, inv: Invocation): TaskRecord {
    if (method === "SendStreamingMessage") return this.acceptMessage(params, inv);
    const task = this.taskFor(params, inv);
    if (task.isTerminal) throw new RpcError(-32004, "Task is in a terminal state", "UNSUPPORTED_OPERATION", { taskId: task.id });
    return task;
  }

  async *stream(id: unknown, task: TaskRecord): AsyncGenerator<string> {
    const queue: StatusEvent[] = [];
    let wake: (() => void) | undefined;
    const listener = (e: StatusEvent) => { queue.push(e); wake?.(); };
    task.listeners.add(listener);
    try {
      yield sse(rpcResult(id, { task: task.snapshot() }));
      if (task.isTerminal || INTERRUPTED.has(task.state)) return;
      while (true) {
        while (queue.length === 0) await new Promise<void>((r) => (wake = r));
        const event = queue.shift()!;
        yield sse(rpcResult(id, { statusUpdate: event }));
        if (TERMINAL.has(event.status.state) || INTERRUPTED.has(event.status.state)) return;
      }
    } finally {
      task.listeners.delete(listener);
    }
  }
}

const sse = (payload: unknown) => `data: ${JSON.stringify(payload)}\n\n`;
