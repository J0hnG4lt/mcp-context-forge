import simpleRestProvider from "@refinedev/simple-rest";
import type { DataProvider } from "@refinedev/core";

import { userManager } from "./oidc";

const API_URL = import.meta.env.VITE_API_URL;

/**
 * fetch-based httpClient that injects the Okta access token as a Bearer
 * Authorization header on every control-plane request.
 *
 * @refinedev/simple-rest expects an axios-like client; we adapt the minimal
 * surface it uses (get/post/put/patch/delete + a shared interceptor) on top of
 * the native fetch API so we can pull a fresh token per call.
 */
async function authorizedFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const user = await userManager.getUser();
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  if (user?.access_token) {
    headers.set("Authorization", `Bearer ${user.access_token}`);
  }
  return fetch(url, { ...init, headers });
}

type AxiosLikeResponse<T> = { data: T; headers: Record<string, string> };

async function request<T>(method: string, url: string, body?: unknown): Promise<AxiosLikeResponse<T>> {
  const res = await authorizedFetch(url, {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    const error: Error & { statusCode?: number } = new Error(text || res.statusText);
    error.statusCode = res.status;
    throw error;
  }

  const headers: Record<string, string> = {};
  res.headers.forEach((value, key) => {
    headers[key] = value;
  });

  const data = res.status === 204 ? (undefined as T) : ((await res.json()) as T);
  return { data, headers };
}

// Minimal axios-compatible shim consumed by @refinedev/simple-rest.
const httpClient = {
  get: <T>(url: string) => request<T>("GET", url),
  post: <T>(url: string, body?: unknown) => request<T>("POST", url, body),
  put: <T>(url: string, body?: unknown) => request<T>("PUT", url, body),
  patch: <T>(url: string, body?: unknown) => request<T>("PATCH", url, body),
  delete: <T>(url: string, config?: { data?: unknown }) => request<T>("DELETE", url, config?.data),
};

export const dataProvider: DataProvider = simpleRestProvider(
  API_URL,
  // The simple-rest provider accepts any axios-compatible client.
  httpClient as never,
);
