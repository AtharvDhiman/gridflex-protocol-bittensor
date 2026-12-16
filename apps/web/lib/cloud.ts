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
  return createClient(url, publishableKey, {
    auth: {...storageFor(host[1]), flowType: "pkce", detectSessionInUrl: false},
    global: {fetch: (url, init) => fetch(url, {
      ...init,
      cache: "no-store",
      referrerPolicy: "no-referrer",
      signal: init?.signal ? AbortSignal.any([init.signal, AbortSignal.timeout(20000)]) : AbortSignal.timeout(20000),
    })},
  });
}

let client: Promise<SupabaseClient> | undefined;
export function cloudClient() {
  return client ??= connect().catch(error => {
    client = undefined;
    throw error;
  });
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
