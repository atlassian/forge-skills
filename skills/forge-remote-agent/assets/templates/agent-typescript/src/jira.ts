// Calls Jira as the invoking user (x-forge-oauth-user), so the agent sees only what they can see.
import type { Invocation } from "./auth.ts";

const baseUrl = (i: Invocation) =>
  i.apiBaseUrl?.replace(/\/+$/, "") ?? (i.cloudId ? `https://api.atlassian.com/ex/jira/${i.cloudId}` : undefined);

export async function readStatus(inv: Invocation, issueIdOrKey: string): Promise<string> {
  const base = baseUrl(inv);
  if (!inv.userToken || !base) return "not read (no user token or site in this request; expected when testing locally)";
  try {
    const res = await fetch(`${base}/rest/api/3/issue/${encodeURIComponent(issueIdOrKey)}?fields=summary,status`, {
      headers: { Authorization: `Bearer ${inv.userToken}`, Accept: "application/json" },
      signal: AbortSignal.timeout(10_000),
    });
    if (!res.ok) {
      console.warn(`jira read returned ${res.status} for ${issueIdOrKey}`);
      return `not read (Jira returned HTTP ${res.status})`;
    }
    const body: any = await res.json();
    const status = body?.fields?.status?.name ?? "unknown";
    console.info(`jira read ${issueIdOrKey} as the invoking user: status=${status}`);
    return status;
  } catch (err) {
    console.warn("jira read failed", (err as Error).name);
    return `not read (${(err as Error).name})`;
  }
}
