"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import type { SupabaseClient, User } from "@supabase/supabase-js";
import { ArrowRight, Cloud, Github, LockKeyhole, LogOut, RefreshCw } from "lucide-react";
import { cloudClient, finishSignIn, startGitHub, takeGitHubFlow, workspaceRedirect } from "../lib/cloud";
import type { Run } from "../lib/api";
import { PrivateLibrary } from "./private-library";
import Link from "./site-link";
import { Card } from "./visuals";
import "../styles/workspace.css";

type AuthView = "Sign in" | "Create account" | "Reset password" | "Update password";
const login = "Sign in";
function authMessage(error: {status?: number; code?: string}) {
  if (error.status === 429) return "Email or sign-in limit reached. Please try again later.";
  switch (error.code) {
    case "email_not_confirmed": return "Confirm your email address before signing in.";
    case "invalid_credentials": return "Check your email and password and try again.";
    case "weak_password": return "Choose a stronger password with letters, numbers and symbols.";
    case "signup_disabled": return "Account creation is currently closed. Guest simulations are available.";
    case "email_address_not_authorized": return "Email delivery is limited to the project team. Continue as a guest.";
    case "same_password": return "Choose a password different from your current one.";
    default: return "Unable to complete this request. Check your details or try again later.";
  }
}

function AccountForm({db, recovery, complete, notice}: {
  db: SupabaseClient; recovery: boolean; complete: () => void; notice: string;
}) {
  const [mode, setMode] = useState<AuthView>(recovery ? "Update password" : login);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(notice);
  const [address, setAddress] = useState("");
  const [github, setGithub] = useState(false);
  const forgot = mode === "Reset password";
  const create = mode === "Create account";
  useEffect(() => {
    if (recovery) return;
    const life = new AbortController();
    const {signal} = life;
    function checkProvider() {
      cloudClient().then(c => c.githubAvailable(signal)).then(enabled => {
        if (!signal.aborted) setGithub(enabled);
      }).catch(() => { if (!signal.aborted) setGithub(false); });
    }
    checkProvider();
    window.addEventListener("online", checkProvider, {signal});
    window.addEventListener("offline", () => setGithub(false), {signal});
    window.addEventListener("pageshow", () => setBusy(false), {signal});
    return () => life.abort();
  }, [recovery]);
  async function continueWithGitHub() {
    if (busy) return;
    setBusy(true);
    setMessage("");
    try {
      await startGitHub(db);
    } catch {
      setMessage("GitHub sign-in is unavailable. Allow browser storage or try again later.");
      setBusy(false);
    }
  }
  function change(next: AuthView) {
    setMessage("");
    setMode(next);
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const values = new FormData(event.currentTarget);
    const email = address.trim();
    const password = String(values.get("password") ?? "");
    takeGitHubFlow();
    const redirectTo = workspaceRedirect();
    setBusy(true);
    setMessage("");
    try {
      if (recovery) {
        const {error} = await db.auth.updateUser({password});
        if (error) setMessage(authMessage(error));
        else complete();
      } else if (forgot) {
        const {error} = await db.auth.resetPasswordForEmail(email, {redirectTo});
        setMessage(error ? authMessage(error) : "If your account can receive email, open the reset link in this browser.");
      } else if (create) {
        const {data, error} = await db.auth.signUp({email, password, options: {emailRedirectTo: redirectTo}});
        if (error) setMessage(authMessage(error));
        else if (!data.session) {
          setMode(login);
          setMessage("Check your inbox and open the confirmation link in this browser. Then sign in.");
        }
      } else {
        const {error} = await db.auth.signInWithPassword({email, password});
        if (error) setMessage(authMessage(error));
      }
    } catch {
      setMessage("Could not connect to the sign-in service. Try again.");
    } finally { setBusy(false); }
  }
  return <section className="card cloud-access" aria-label="Private cloud workspace">
    <div className="cloud-info">
      <div className="cloud-caption"><Cloud size={16}/> Private cloud</div>
      <h2>{recovery ? "Choose a new password" : "Pick up where you left off"}</h2>
      <p>{recovery ? "Set a new password to return to your saved simulations." :
        "Save up to 50 scenarios with their results. Open them on another device and compare plans as tariffs change."}</p>
      <div className="cloud-privacy"><LockKeyhole size={15}/> Only your account can open your saves.</div>
      {!recovery && <Link className="small-link" href="/console/scenarios">Continue as a guest <ArrowRight size={14}/></Link>}
    </div>
    <form onSubmit={submit} aria-label={mode}>
      <fieldset disabled={busy} className="cloud-fields">
        {github && !forgot && !recovery && <>
          <button type="button" className="cloud-github" onClick={continueWithGitHub}>
            <Github size={18} aria-hidden="true"/> Continue with GitHub
          </button>
          <div className="cloud-divider">or use email</div>
        </>}
        {!recovery && !forgot && <div className="cloud-tabs">
          {([login, "Create account"] as const).map(name =>
            <button type="button" key={name} aria-pressed={mode === name} onClick={() => change(name)}>{name}</button>)}
        </div>}
        {forgot && <h2>Reset password</h2>}
        {!recovery && <label>Email address<input type="email" required autoComplete="email" name="email"
          value={address} onChange={event => setAddress(event.target.value)}/></label>}
        {!forgot && <label>{recovery ? "New password" : "Password"}
          <input key={mode} required type="password" name="password" minLength={mode === login ? 1 : 8}
            autoComplete={mode === login ? "current-password" : "new-password"}
            placeholder={mode === login ? undefined : "At least 8 characters"}/></label>}
        {(create || forgot) && <p className="muted">Email links are available to project team members.{github && create && " Other users can continue with GitHub."}</p>}
        <div className="cloud-inline">
          <button className="pill gold" type="submit">{busy ? "Working…" : forgot ? "Send reset link" : mode}<ArrowRight size={15}/></button>
          {mode === login && <button type="button" className="text-button" onClick={() => change("Reset password")}>Forgot password?</button>}
          {forgot && <button type="button" className="text-button" onClick={() => change(login)}>Back to sign in</button>}
          {recovery && <button type="button" className="text-button" onClick={() => complete()}>Cancel</button>}
        </div>
      </fieldset>
      {message && <p className="feedback" role="status">{message}</p>}
    </form>
  </section>;
}

export function CloudWorkspace({guestRun, children}: {guestRun?: Run; children: ReactNode}) {
  const [db, setDb] = useState<SupabaseClient>();
  const [user, setUser] = useState<User | null>();
  const [recovery, setRecovery] = useState(false);
  const [notice, setNotice] = useState("");
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    let mounted = true;
    let unsubscribe: (() => void) | undefined;
    async function connect() {
      const {db: client} = await cloudClient();
      if (!mounted) return;
      const result = await finishSignIn(client);
      if (!mounted) return;
      if (result.notice) setNotice(result.notice);
      if (result.recovery) setRecovery(true);
      setDb(client);
      const {data} = client.auth.onAuthStateChange((_event, session) => {
        if (!mounted) return;
        setUser(session?.user ?? null);
        if (!session) setRecovery(false);
        else setNotice("");
      });
      unsubscribe = () => data.subscription.unsubscribe();
    }
    connect().catch(() => { if (mounted) setFailed(true); });
    return () => { mounted = false; unsubscribe?.(); };
  }, [retry]);

  async function signOut() {
    if (!db) return;
    setLeaving(true);
    try {
      const {error} = await db.auth.signOut({scope: "local"});
      if (error) setNotice("Sign out failed. Reconnect and try again.");
    } catch {
      setNotice("Sign out failed. Reconnect and try again.");
    } finally { setLeaving(false); }
  }
  if (failed) return <><Card title="Cloud unavailable" detail="Your guest workspace is still available.">
    <button className="action" onClick={() => { setFailed(false); setRetry(current => current + 1); }}>
      <RefreshCw size={14}/> Retry connection</button>
  </Card>{children}</>;
  if (!db || user === undefined) return <p className="muted" role="status">Opening your workspace…</p>;
  if (!user || recovery) return <>
    <AccountForm key={recovery ? "recover" : "signin"} db={db} recovery={recovery}
      complete={() => setRecovery(false)} notice={notice}/>
    {!user && children}
  </>;
  return <>
    <div className="cloud-account">
      <div><span className="cloud-caption"><LockKeyhole size={14}/> Private cloud</span><strong>{user.email}</strong></div>
      <button className="action" disabled={leaving} onClick={signOut}><LogOut size={15}/> Sign out</button>
    </div>
    {notice && <p className="feedback" role="alert">{notice}</p>}
    <PrivateLibrary key={user.id} userId={user.id} db={db} guestRun={guestRun}/>
  </>;
}
