import { UserManager, WebStorageStateStore, type UserManagerSettings } from "oidc-client-ts";

/**
 * Shared Okta OIDC client configured for the Authorization Code + PKCE flow.
 *
 * The UserManager owns token storage (access/id tokens, refresh handling) and
 * is consumed by both the auth provider and the data provider's bearer-token
 * fetch wrapper.
 */
const settings: UserManagerSettings = {
  authority: import.meta.env.VITE_OKTA_ISSUER,
  client_id: import.meta.env.VITE_OKTA_CLIENT_ID,
  redirect_uri: `${window.location.origin}/callback`,
  post_logout_redirect_uri: window.location.origin,
  response_type: "code",
  // openid/profile/email for identity, plus a custom scope the gateway API
  // validates. Roles/teams are expected as claims on the access token.
  scope: "openid profile email gateway.admin",
  // PKCE is the default for response_type "code"; make it explicit.
  loadUserInfo: true,
  automaticSilentRenew: true,
  userStore: new WebStorageStateStore({ store: window.localStorage }),
};

export const userManager = new UserManager(settings);

export const OIDC_STORAGE_KEY = `oidc.user:${settings.authority}:${settings.client_id}`;
