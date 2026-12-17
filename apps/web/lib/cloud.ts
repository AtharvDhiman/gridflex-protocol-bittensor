import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import type { Run, Settings } from "./api";

export type CloudEntry = {
  id: string;
  created_at: string;
  scenario: Settings;
  has_result: boolean;
  provenance: "user-simulation";
};
export type Snapshot = Pick<CloudEntry, "id" | "scenario"> & { result: Run | null };

// Use separate tab sessions. The PKCE verifier alone must also be accessible to
// an email link opened in another tab of the same browser.
function storageFor(project: string) {
  const prefix = "gridflex-cloud-" + project;
  const tab = crypto.randomUUID();
  const storageKey = prefix + "-" + tab;
  const entry = (key: string) => key.endsWith("-code-verifier")
    ? [localStorage, key.replace(storageKey, prefix)] as const
    : [sessionStorage, key.replace(storageKey, prefix)] as const;
  try {
    sessionStorage.setItem(storageKey, "");
    sessionStorage.removeItem(storageKey);
    return {
      storageKey,
      storage: {
        getItem(key: string) {
          const [store, name] = entry(key);
          return store.getItem(name);
        },
        setItem(key: string, value: string) {
          const [store, name] = entry(key);
          // GridFlex only needs a Supabase session. The OAuth provider's own
          // credentials must never be persisted, including on session refresh.
          if (key === storageKey) {
            const session = JSON.parse(value);
            delete session.provider_token;
            delete session.provider_refresh_token;
            value = JSON.stringify(session);
          }
          store.setItem(name, value);
        },
        removeItem(key: string) {
          const [store, name] = entry(key);
          store.removeItem(name);
        },
      },
    };
  } catch {
    return { storageKey, persistSession: false };
  }
}

async function connect() {
  const response = await fetch("/cloud.json", {cache: "no-store", signal: AbortSignal.timeout(10000)});
  if (!response.ok) throw Error("Workspace configuration unavailable.");
  const {url, publishableKey} = await response.json();
  const host = typeof url === "string" && /^https:\/\/([a-z0-9]+)\.supabase\.co\/?$/.exec(url);
  if (!host || typeof publishableKey !== "string" || !/^sb_publishable_[A-Za-z0-9_-]+$/.test(publishableKey)) {
    throw Error("Workspace configuration unavailable.");
  }
  const db = createClient(url, publishableKey, {
    auth: {...storageFor(host[1]), flowType: "pkce", detectSessionInUrl: false},
    global: {fetch: (url, init) => fetch(url, {
      ...init,
      cache: "no-store",
      referrerPolicy: "no-referrer",
      signal: init?.signal ? AbortSignal.any([init.signal, AbortSignal.timeout(20000)]) : AbortSignal.timeout(20000),
    })},
  });
  async function githubAvailable(signal: AbortSignal) {
    // Keep this check independent of account data. A deployment can enable
    // the provider without rebuilding or giving the frontend an OAuth secret.
    if (!navigator.onLine || !window.isSecureContext || !crypto.subtle) return false;
    const response = await fetch(new URL("/auth/v1/settings", url), {
      headers: {apikey: publishableKey},
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
      signal: AbortSignal.any([signal, AbortSignal.timeout(6000)]),
    });
    return response.ok && (await response.json()).external?.github === true;
  }
  return {db, githubAvailable};
}

let client: ReturnType<typeof connect> | undefined;
export function cloudClient() {
  return client ??= connect().catch(error => {
    client = undefined;
    throw error;
  });
}

export function workspaceRedirect() {
  const root = "/console/workspace/";
  return location.origin + (location.host === "atharvdhiman-gridflex-protocol.static.hf.space"
    ? root + "index.html" : root);
}

// Keep the callback allowlist exact. The SDK stores a unique PKCE verifier
// for each flow. Remember only that flow's identifier within the initiating tab.
const githubFlow = "gridflex-github-flow";

// The tab can also return from GitHub via Back, with no callback. Discard
// that pending flow before starting email auth so its verifier cannot win.
export function takeGitHubFlow() {
  try {
    const flow = sessionStorage.getItem(githubFlow);
    sessionStorage.removeItem(githubFlow);
    return flow;
  } catch {
    // Password sign-in can still use an in-memory session without storage.
    return null;
  }
}

export async function startGitHub(db: SupabaseClient) {
  if (!navigator.onLine || !window.isSecureContext || !crypto.subtle) throw Error("Sign-in unavailable");
  const {data, error} = await db.auth.signInWithOAuth({
    provider: "github",
    options: {redirectTo: workspaceRedirect(), skipBrowserRedirect: true},
  });
  if (error || !data.flowId || !data.url) throw Error("Sign-in unavailable");
  sessionStorage.setItem(githubFlow, data.flowId);
  location.assign(data.url);
}

export async function finishSignIn(db: SupabaseClient) {
  const callback = new URL(location.href);
  const hash = new URLSearchParams(callback.hash.slice(1));
  const code = callback.searchParams.get("code");
  const error = callback.searchParams.get("error") || hash.get("error");
  if (!code && !error && !hash.has("access_token")) return {};
  history.replaceState(history.state, "", callback.pathname);
  const storedFlow = takeGitHubFlow();
  if (error === "access_denied") return {notice:"Sign-in cancelled. You can try again or continue as a guest."};
  // Never display OAuth error descriptions, tokens or other callback data.
  const flowId = callback.searchParams.get("sb_flow_id") || storedFlow;
  const exchange = code && !error && await db.auth.exchangeCodeForSession(code, flowId ? {flowId} : undefined);
  if (!exchange || exchange.error) return {notice:"Sign-in could not be completed. Try again in the same browser."};
  return {recovery:"redirectType" in exchange.data && exchange.data.redirectType === "recovery"};
}

// Public simulations go through lib/api. Only this client can access a private
// workspace, and only the authenticated user's token is sent to the RPC.
export async function workspaceRPC<T>(db: SupabaseClient, method: "list" | "save" | "get" | "delete",
  args: Record<string, unknown> = {}, signal?: AbortSignal) {
  const request = db.rpc("gf_workspace_" + method, args);
  const {data, error, status} = await (signal ? request.abortSignal(signal) : request);
  if (error) {
    if (error.code === "P0001") throw Error("All 50 spaces are in use. Delete one saved scenario to make room.");
    if (error.code === "23514") throw Error("Check your scenario name and values before saving.");
    if (status === 401 || status === 403) throw Error("Sign out and sign in again to access your scenarios.");
    throw Error(method === "save" ? "Save could not be confirmed. Refresh the list before trying again." :
      "Could not reach your workspace. Check the connection and try again.");
  }
  return data as T;
}
