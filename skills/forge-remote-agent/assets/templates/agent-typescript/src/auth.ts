// Forge Invocation Token (FIT) verification: issuer `forge/invocation-token`, audience
// `ari:cloud:ecosystem::app/<your app id>`, RS256 signature from the Forge JWKS, not expired.
import type { IncomingHttpHeaders } from "node:http";
import { createRemoteJWKSet, jwtVerify, type JWTVerifyGetKey } from "jose";
import { appAri, type Settings } from "./config.ts";

export class AuthError extends Error {}

export interface Invocation {
  verified: boolean;
  installationId?: string;
  cloudId?: string;
  apiBaseUrl?: string;
  environment?: string;
  principal?: string;
  userToken?: string;
  systemToken?: string;
}

export const logFields = (i: Invocation) => ({
  verified: i.verified,
  installationId: i.installationId,
  cloudId: i.cloudId,
  environment: i.environment,
  principal: i.principal,
  hasUserToken: Boolean(i.userToken),
  hasSystemToken: Boolean(i.systemToken),
});

const header = (h: IncomingHttpHeaders, name: string) => {
  const v = h[name];
  return Array.isArray(v) ? v[0] : v;
};

export class FitVerifier {
  private keys: JWTVerifyGetKey | undefined;

  constructor(private settings: Settings, keys?: JWTVerifyGetKey) {
    this.keys = keys ?? (settings.authMode === "fit" ? createRemoteJWKSet(new URL(settings.jwksUrl)) : undefined);
  }

  async verify(headers: IncomingHttpHeaders): Promise<Invocation> {
    const userToken = header(headers, "x-forge-oauth-user");
    const systemToken = header(headers, "x-forge-oauth-system");
    if (this.settings.authMode === "none") return { verified: false, userToken, systemToken };

    const [scheme, token] = (header(headers, "authorization") ?? "").split(" ");
    if (scheme?.toLowerCase() !== "bearer" || !token) throw new AuthError("missing bearer token");
    let payload: Record<string, any>;
    try {
      ({ payload } = await jwtVerify(token, this.keys!, {
        issuer: "forge/invocation-token",
        audience: appAri(this.settings),
        algorithms: ["RS256"],
        requiredClaims: ["exp"],
        clockTolerance: 30,
      }));
    } catch (err) {
      throw new AuthError(`invalid invocation token: ${(err as Error).name}`);
    }
    const app = payload.app ?? {};
    if (app.id !== appAri(this.settings)) throw new AuthError("invocation token app.id does not match FORGE_APP_ID");
    const installCtx = (app.installation?.contexts ?? app.installationContexts ?? []).find((c: any) => c?.cloudId);
    const inv: Invocation = {
      verified: true,
      installationId: app.installationId,
      cloudId: payload.context?.cloudId ?? installCtx?.cloudId,
      apiBaseUrl: app.apiBaseUrl ?? app.apiBaseURL,
      environment: app.environment?.type ?? app.environment?.id,
      principal: payload.principal,
      userToken,
      systemToken,
    };
    console.info("invocation token verified", logFields(inv));
    return inv;
  }
}
