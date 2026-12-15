"use client";

import Link from "../../components/site-link";

export default function ConsoleError({reset}:{reset:()=>void}){
  return <section className="card" role="alert">
    <div className="card-head"><div><h2>Console view unavailable</h2><p>Retry the page or return to the command center.</p></div></div>
    <div className="form-actions">
      <button className="action" onClick={reset}>Retry view</button>
      <Link className="small-link" href="/console">Command center</Link>
    </div>
  </section>;
}
