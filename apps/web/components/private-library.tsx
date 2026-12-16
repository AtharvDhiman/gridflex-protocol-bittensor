"use client";

import { useQuery } from "@tanstack/react-query";
import type { SupabaseClient } from "@supabase/supabase-js";
import { ArrowDownToLine, ArrowRight, ChartNoAxesCombined, File, Plus, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { exportFile, initial, money, number, timeline, type Run, type Settings } from "../lib/api";
import { workspaceRPC, type CloudEntry, type Snapshot } from "../lib/cloud";
import { ScenarioStudio } from "./scenario-studio";
import { Card, Plot } from "./visuals";

const when = new Intl.DateTimeFormat("en", {day: "numeric", month: "short", hour: "numeric", minute: "2-digit"});
const newDraft = {id: "", scenario: initial, result: null};

function Report({run}: {run: Run}) {
  const winner = run.miners.find(row => row?.name === run.winner);
  return <Card title={run.scenario.name} detail="Private simulation · User data · Synthetic inputs"
    className="workspace-report cloud-report" extra={<button className="action" onClick={() =>
      exportFile("gridflex-simulation.json", JSON.stringify(run, null, 2), "application/json")}>
      <ArrowDownToLine size={15}/> Download JSON</button>}>
    <dl className="cloud-summary">
      <div><dt>Selected plan</dt><dd>{winner?.name ?? "No feasible plan"}</dd></div>
      <div><dt>Baseline cost</dt><dd>{money(run.baseline.cost)}</dd></div>
      <div><dt>Plan cost</dt><dd>{winner ? money(winner.report.cost) : "—"}</dd></div>
      <div><dt>Peak demand</dt><dd>{winner ? number(winner.report.peak) + " kW" : "—"}</dd></div>
    </dl>
    <Plot rows={timeline(run, winner)} series={[
      {key: "grid", label: "Planned grid import", area: true}, {key: "solar", label: "Solar"},
      {key: "load", label: "Demand"}, {key: "baseline", label: "Baseline grid import"},
    ]} interactive yUnit=" kW"/>
  </Card>;
}

// Saved JSON is private user content. Only render the chart if the fields it
// needs are present, even for records written outside this UI.
function readable(run: Run) {
  const size = run?.challenge?.load_kw?.length;
  const series = [run?.challenge?.load_kw, run?.challenge?.tariff, run?.challenge?.solar_kw, run?.challenge?.carbon];
  const winner = run?.miners?.find(row => row?.name === run.winner);
  const validSchedule = (rows: Run["miners"][number]["dispatch"]["schedule"]) =>
    Array.isArray(rows) && rows.length === size && rows.every(row => Number.isFinite(row?.grid_import));
  return run.provenance === "simulation" && typeof run.scenario?.name === "string" &&
    Number.isFinite(run?.baseline?.cost) && size > 0 && size <= 96 && Number.isFinite(run.challenge.interval_h) &&
    series.every(values => Array.isArray(values) && values.length === size && values.every(Number.isFinite)) &&
    (!run.baseline_dispatch || validSchedule(run.baseline_dispatch.schedule)) &&
    ((run.winner === null && run.status !== "complete") ||
      (typeof winner?.name === "string" && Number.isFinite(winner?.report?.cost) &&
      Number.isFinite(winner?.report?.peak) && Array.isArray(winner?.report?.soc) && validSchedule(winner?.dispatch?.schedule)));
}

export function PrivateLibrary({db, userId, guestRun}: {db: SupabaseClient; userId: string; guestRun?: Run}) {
  const list = useQuery({
    queryKey: ["private-simulations", userId],
    queryFn: ({signal}) => workspaceRPC<CloudEntry[]>(db, "list", {}, signal),
    gcTime: 0, retry: false, refetchOnWindowFocus: true, staleTime: 0,
  });
  const [draft, setDraft] = useState<Snapshot>(newDraft);
  const [report, setReport] = useState<Run>();
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState("");
  const [notice, setNotice] = useState("");
  const [filter, setFilter] = useState("");
  const items = list.data ?? [];
  const rows = items.filter(item => item.scenario.name.toLowerCase().includes(filter.trim().toLowerCase()));
  function load(item: Snapshot) {
    setDraft(item);
    setReport(item.result ?? undefined);
    setRevision(current => current + 1);
    setConfirm("");
    setNotice("");
    requestAnimationFrame(() => document.getElementById("private-editor")?.focus());
  }
  async function open(id: string) {
    setBusy(true);
    try {
      const item = await workspaceRPC<Snapshot | null>(db, "get", {p_id: id});
      if (!item) { setNotice("This scenario is no longer available."); void list.refetch(); return; }
      if (item.result && !readable(item.result)) {
        load({...item, result: null});
        setNotice("Saved settings loaded. Run the simulation again to recreate its result.");
      } else load(item);
    } catch (error) { setNotice((error as Error).message); }
    finally { setBusy(false); }
  }
  async function remove(row: CloudEntry) {
    setBusy(true);
    try {
      const removed = await workspaceRPC<boolean>(db, "delete", {p_id: row.id});
      if (row.id === draft.id) load(newDraft);
      setConfirm("");
      setNotice(removed ? "Scenario deleted." : "This scenario is no longer available.");
      await list.refetch();
    } catch (error) { setNotice((error as Error).message); }
    finally { setBusy(false); }
  }
  async function save(scenario: Settings, result?: Run) {
    const id = await workspaceRPC<string>(db, "save", {p_scenario: scenario, p_result: result ?? null});
    setDraft({id, scenario, result: result ?? null});
    setFilter("");
    setNotice("");
    setConfirm("");
    await list.refetch();
  }
  return <>
    <Card className="cloud-shelf" title="Saved scenarios" detail={list.data ? items.length + " of 50 saved" : "Private library"}
      extra={<div className="cloud-inline">
        <button className="action" disabled={busy || list.isFetching} onClick={() => { setNotice(""); void list.refetch(); }}>
          <RefreshCw size={14}/> Refresh</button>
        <button className="action" disabled={busy} onClick={() => load(newDraft)}><Plus size={15}/> New scenario</button>
      </div>}>
      {list.isPending && <p className="muted" role="status">Loading your saved scenarios…</p>}
      {list.isError && <p className="fail feedback" role="alert">{list.error.message}</p>}
      {list.isSuccess && !items.length && <p className="muted">Your first save will appear here. Start with the private scenario below.</p>}
      {(items.length > 4 || filter) && <input type="search" aria-label="Search saved scenarios" placeholder="Search by name"
        value={filter} onChange={event => setFilter(event.target.value)}/>}
      {!rows.length && items.length > 0 && <p className="muted">No matching saves.</p>}
      <div className="cloud-rows">
        {rows.map(row => {
          const Icon = row.has_result ? ChartNoAxesCombined : File;
          return <div key={row.id} className="cloud-row" data-current={draft.id === row.id}>
            {confirm === row.id ? <>
              <span>Delete “{row.scenario.name}” permanently?</span>
              <div className="cloud-inline"><button disabled={busy} className="action" onClick={() => setConfirm("")}>Cancel</button>
                <button disabled={busy} className="action fail" onClick={() => void remove(row)}>Delete permanently</button></div>
            </> : <>
              <button className="cloud-open" disabled={busy} onClick={() => void open(row.id)}>
                <Icon size={18}/><span><strong>{row.scenario.name}</strong>
                  <small>{row.has_result ? "With result" : "Inputs only"} · {when.format(new Date(row.created_at))}</small></span>
                <ArrowRight size={15}/>
              </button>
              <button className="cloud-remove" aria-label={"Delete " + row.scenario.name} disabled={busy}
                onClick={() => setConfirm(row.id)}><Trash2 size={15}/></button>
            </>}
          </div>;
        })}
      </div>
      {guestRun && <button className="action cloud-import" disabled={busy}
        onClick={() => load({id: "", scenario: guestRun.scenario, result: guestRun})}>
        Load last guest simulation <ArrowRight size={14}/></button>}
      {notice && <p className="feedback" role="status">{notice}</p>}
    </Card>
    <div id="private-editor" tabIndex={-1}>
      <ScenarioStudio key={revision} initialSettings={draft.scenario} onRun={setReport}
        cloud={{report: draft.result ?? undefined, save, onBusy: setBusy, onEdit: () => setReport(undefined)}}/>
    </div>
    {report && <Report run={report}/>}
  </>;
}
