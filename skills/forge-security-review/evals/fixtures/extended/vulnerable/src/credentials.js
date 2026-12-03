import { fetch, storage } from '@forge/api';

// forge-atlassian-credential-usage (Bearer header from an Atlassian-named token)
export async function listOrgUsers(orgId, atlassianApiToken) {
  const res = await fetch(`https://directory.example.com/orgs/${encodeURIComponent(orgId)}/users`, {
    headers: { Authorization: `Bearer ${atlassianApiToken}` },
  });
  return res.status;
}

// forge-atlassian-credential-usage (secret read under an Atlassian credential name)
export async function loadOrgKey() {
  return storage.getSecret('admin:org-api-key:v1');
}

// forge-atlassian-credential-usage (hardcoded literal; the value is a placeholder)
const ATLASSIAN_ORG_API_KEY = "EXAMPLEorgApiKey0000000000000000";

// forge-atlassian-credential-usage (base64 encoding of a personal access token)
export function encodeToken(jiraPersonalAccessToken) {
  return Buffer.from(jiraPersonalAccessToken).toString('base64');
}

// forge-atlassian-credential-usage (generic name, sent as a Bearer credential to an Atlassian host)
export async function listOrgs(orgApiKey) {
  const res = await fetch('https://api.atlassian.com/admin/v1/orgs', {
    headers: { Authorization: `Bearer ${orgApiKey}` },
  });
  return res.status;
}

// forge-atlassian-oauth-token-exchange (direct call, and a URL held in a constant)
const TOKEN_URL = 'https://auth.atlassian.com/oauth/token';
export async function exchange(clientId, clientSecret) {
  const res = await fetch('https://auth.atlassian.com/oauth/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ grant_type: 'client_credentials', client_id: clientId, client_secret: clientSecret }),
  });
  return res.status;
}
export async function refresh(body) {
  const res = await fetch(TOKEN_URL, { method: 'POST', body });
  return res.status;
}

export const orgKeyLength = ATLASSIAN_ORG_API_KEY.length;
