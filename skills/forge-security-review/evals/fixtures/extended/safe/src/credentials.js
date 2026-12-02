import api, { fetch, route, storage } from '@forge/api';

// Product access goes through the platform; the app holds no Atlassian credential.
export async function listProjects() {
  const res = await api.asUser().requestJira(route`/rest/api/3/project/search`);
  return res.status;
}

// A third-party credential under a third-party name, kept in secret storage.
export async function notify(text) {
  const chatToken = await storage.getSecret('chat-bot-token');
  const res = await fetch('https://chat.example.com/api/post', {
    method: 'POST',
    headers: { Authorization: `Bearer ${chatToken}` },
    body: JSON.stringify({ text }),
  });
  return res.status;
}

// Another provider's personal access token. The name is generic, the secret key and the host are
// that provider's, so this is not an Atlassian credential.
export async function codeHostUser() {
  const githubPersonalAccessToken = await storage.getSecret('github-personal-access-token');
  const res = await fetch('https://api.github.com/user', {
    headers: { Authorization: `Bearer ${githubPersonalAccessToken}` },
  });
  return res.status;
}

// A generically named organisation key and personal access token for a third-party service.
export async function vendorOrg(orgApiKey) {
  const res = await fetch('https://api.vendor.example.com/org', {
    headers: { Authorization: `Bearer ${orgApiKey}` },
  });
  return res.status;
}
export const encodeVendorToken = (personalAccessToken) => Buffer.from(personalAccessToken).toString('base64');

// An organisation key that names its vendor is that vendor's credential.
export const loadVendorOrgKey = () => storage.getSecret('vendor-org-api-key');

// Names and messages that mention a credential but do not hold one.
const ORG_API_KEY_STORAGE_KEY = 'settings:org-api-key:v1';
const ATLASSIAN_API_TOKEN_MESSAGE = "This app does not collect Atlassian API tokens.";
// The Atlassian token endpoint in documentation only: https://auth.atlassian.com/oauth/token
const OAUTH_DOCS_LINK = 'https://auth.atlassian.com/oauth/token';

// Another provider's token endpoint.
export async function thirdPartyExchange(body) {
  const res = await fetch('https://login.example.com/oauth/token', { method: 'POST', body });
  return res.status;
}

export const info = () => `${ATLASSIAN_API_TOKEN_MESSAGE} ${OAUTH_DOCS_LINK} ${ORG_API_KEY_STORAGE_KEY}`;
