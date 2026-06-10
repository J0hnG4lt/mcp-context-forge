/** Shared TypeScript contracts mirroring the control-plane REST API. */

export type Visibility = "private" | "team" | "public";
export type Transport = "http" | "sse" | "stdio";
export type AuthType = "none" | "bearer" | "oauth" | "headers" | "passthrough";
export type TeamRole = "team_admin" | "developer" | "viewer";

export interface VirtualServer {
  id: string;
  name: string;
  slug: string;
  description?: string;
  team_id?: string;
  owner_email?: string;
  visibility: Visibility;
  enabled: boolean;
  /** Upstream IDs attached to this virtual server. */
  upstream_ids?: string[];
}

export interface UpstreamServer {
  id: string;
  name: string;
  slug: string;
  description?: string;
  team_id?: string;
  owner_email?: string;
  visibility: Visibility;
  enabled: boolean;
  transport: Transport;
  url: string;
  auth_type: AuthType;
}

export interface TeamMember {
  email: string;
  role: TeamRole;
}

export interface Team {
  id: string;
  name: string;
  slug: string;
  members?: TeamMember[];
}

export interface Token {
  id: string;
  name: string;
  created_at?: string;
  expires_at?: string;
  revoked: boolean;
}

/** Response shape from POST /tokens — plaintext token is shown exactly once. */
export interface TokenCreateResponse extends Token {
  token: string;
}
