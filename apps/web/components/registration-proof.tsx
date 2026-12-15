"use client";

import { ArrowUpRight, BadgeCheck, Check, Copy, FileJson, Radio } from "lucide-react";
import Link from "./site-link";
import { useEffect, useRef, useState } from "react";
import { readTestnet, type LiveReadback } from "../lib/testnet-readback";
import proof from "../public/registration-721.json";
import deployment from "../public/deployment-721.json";
import weights from "../public/weights-721.json";

const verified = proof.registration_verified && proof.mode === "public-testnet" && proof.network === "test"
  && proof.event === "SubtensorModule.NetworkAdded" && proof.registered_at_block <= proof.finalized_block;
const registeredAt = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
}).format(new Date(proof.timestamp_utc));
const activated = deployment.netuid === proof.netuid && deployment.network === proof.network
  && deployment.first_emission_block <= deployment.finalized_block
  && deployment.transactions.some(tx => tx.extrinsic_hash === proof.extrinsic_hash)
  && deployment.transactions.some(tx => tx.event === "FirstEmissionBlockNumberSet");

export function RegistrationLink(){
  if (!verified) return null;
  return <Link className="registration-link" href="/console/network#registration"
    aria-label={`View Bittensor testnet registration for NetUID ${proof.netuid}`}>
    <BadgeCheck size={15} aria-hidden/> Testnet · NetUID {proof.netuid} <ArrowUpRight size={13} aria-hidden/>
  </Link>;
}

export function RegistrationProof(){
  const hash = useRef<HTMLInputElement>(null);
  const [copyState, setCopyState] = useState<"Copy hash"|"Copied"|"Hash selected">("Copy hash");
  if (!verified) return null;

  async function copyHash(){
    try {
      await navigator.clipboard.writeText(proof.extrinsic_hash);
      setCopyState("Copied");
    } catch {
      hash.current?.focus();
      hash.current?.select();
      setCopyState("Hash selected");
    }
  }

  return <section id="registration" aria-labelledby="registration-title" className="card registration-proof">
    <div className="registration-title">
      <BadgeCheck size={24} aria-hidden/>
      <div><h2 id="registration-title">Bittensor public testnet</h2><span>Verified registration record</span></div>
    </div>
    <strong>NetUID {proof.netuid}</strong>
    <div className="registration-details">
      <div>Extrinsic <code>{proof.extrinsic_id}</code></div>
      <time dateTime={proof.timestamp_utc}>{registeredAt} IST</time>
    </div>
    <a className="action" href="/registration-721.json" download><FileJson size={15} aria-hidden/> Receipt JSON</a>
    {activated && <div className="deployment-details">
      <div><span>Activated</span><strong>Block {deployment.first_emission_block.toLocaleString("en-US")}</strong></div>
      <div><span>Registered miner UIDs</span><strong>{deployment.miners.map(m=>m.uid).join(" · ")}</strong></div>
      {settled&&<div><span>Permit at block {weights.receipt_block.toLocaleString("en-US")}</span>
        <strong>Validator UID {weights.validator_uid}</strong></div>}
      <a className="action" href="/deployment-721.json" download><FileJson size={15} aria-hidden/> Deployment JSON</a>
    </div>}
    <div className="registration-hash">
      <input ref={hash} aria-label="Registration extrinsic hash" value={proof.extrinsic_hash} readOnly
        onFocus={event=>event.currentTarget.select()}/>
      <button className="action" onClick={copyHash} type="button" aria-live="polite">
        {copyState==="Copied"?<Check size={14} aria-hidden/>:<Copy size={14} aria-hidden/>}{copyState}
      </button>
    </div>
    {activated&&settled&&<WeightProof/>}
  </section>;
}

const settled = weights.verified && weights.network === proof.network && weights.netuid === proof.netuid
  && weights.status === "verified-reveal" && weights.signer === proof.owner_hotkey
  && weights.verification_block <= weights.finalized_block && weights.verification_block > weights.receipt_block;

function WeightProof(){
  const [result,setResult]=useState<LiveReadback|"busy"|"failed"|null>(null);
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  async function check(){
    const controller=new AbortController();
    pending.current=controller;
    setResult("busy");
    try{
      const readback=await readTestnet(weights,controller.signal);
      if(!controller.signal.aborted)setResult(readback);
    }catch{
      if(!controller.signal.aborted)setResult("failed");
    }
  }
  return <div className="weight-proof">
    <div className="weight-copy">
      <h3>Verified weight reveal</h3>
      <p>Commit <code>{weights.extrinsic_id}</code> · Revealed at block {weights.verification_block.toLocaleString("en-US")}</p>
      <p>Recorded campus dispatch · Single operator · Temporary HTTPS closed</p>
    </div>
    <div className="weight-allocation" aria-label="Recorded on-chain weights">
      {Object.entries(weights.observed_normalized_weights).map(([uid,value])=>
        <div key={uid}><span>UID {uid}</span><meter min={0} max={1} value={value} aria-label={`UID ${uid} weight`}/>
          <strong>{(100*value).toFixed(2)}%</strong></div>)}
    </div>
    <div className="weight-actions">
      <button type="button" className="action" disabled={result==="busy"} onClick={check}>
        <Radio size={15} aria-hidden/>{result==="busy"?"Checking…":"Check live testnet"}
      </button>
      <a className="action" href="/weights-721.json" download><FileJson size={15} aria-hidden/> Weights JSON</a>
    </div>
    <p className="live-readback" role="status">
      {!result&&"Check both block hashes, participant keys and the weight row directly on the official Bittensor testnet."}
      {result==="busy"&&"Reading a finalized testnet block…"}
      {result==="failed"&&"Could not verify the latest state. The recorded evidence remains available."}
      {result&&typeof result==="object"&&<>
        Finalized block {result.height.toLocaleString("en-US")} · Checked {new Date(result.checkedAt).toLocaleTimeString()} · Both block hashes match ·
        {" "}{result.identities?"Owner and three keys match":"Key records differ"} · {result.weights?"Weights match":"Weight record differs"}
      </>}
    </p>
  </div>;
}
