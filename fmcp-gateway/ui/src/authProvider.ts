import type { AuthProvider } from "@refinedev/core";
import type { User } from "oidc-client-ts";

import { userManager } from "./oidc";

/**
 * Decode the JWT payload without verifying the signature.
 *
 * Verification happens server-side at the gateway; the UI only reads claims
 * (roles/teams) for menu gating and is never the security boundary.
 */
function decodeJwt(token?: string): Record<string, unknown> {
  if (!token) return {};
  try {
    const payload = token.split(".")[1];
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    return JSON.parse(json) as Record<string, unknown>;
  } catch {
    return {};
  }
}

async function getStoredUser(): Promise<User | null> {
  const user = await userManager.getUser();
  if (!user || user.expired) return null;
  return user;
}

/**
 * Okta OIDC auth provider using Authorization Code + PKCE via oidc-client-ts.
 *
 * The access token is held by the UserManager and read on demand by the
 * data provider. getPermissions() surfaces roles/teams claims so Refine pages
 * and the menu can gate functionality.
 */
export const authProvider: AuthProvider = {
  login: async () => {
    // Kick off the redirect to Okta. The browser leaves the SPA here; the
    // /callback route completes the exchange (see App.tsx OidcCallback).
    await userManager.signinRedirect();
    return { success: true };
  },

  logout: async () => {
    await userManager.signoutRedirect();
    return { success: true, redirectTo: "/login" };
  },

  check: async () => {
    const user = await getStoredUser();
    if (user) {
      return { authenticated: true };
    }
    return {
      authenticated: false,
      redirectTo: "/login",
      logout: true,
    };
  },

  onError: async (error) => {
    if (error?.response?.status === 401 || error?.statusCode === 401) {
      return { logout: true, redirectTo: "/login", error };
    }
    return { error };
  },

  getIdentity: async () => {
    const user = await getStoredUser();
    if (!user) return null;
    const profile = user.profile ?? {};
    return {
      id: (profile.sub as string) ?? "",
      name: (profile.name as string) ?? (profile.preferred_username as string) ?? "",
      email: profile.email as string | undefined,
      avatar: profile.picture as string | undefined,
    };
  },

  getPermissions: async () => {
    const user = await getStoredUser();
    if (!user) return null;

    // Roles/teams may live on the access token (preferred) or the id token.
    const accessClaims = decodeJwt(user.access_token);
    const idClaims = (user.profile ?? {}) as Record<string, unknown>;

    const roles = (accessClaims.roles ?? idClaims.roles ?? []) as string[];
    const teams = (accessClaims.teams ?? idClaims.teams ?? []) as string[];

    return { roles, teams };
  },
};
