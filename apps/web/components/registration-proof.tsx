"use client";

import { ArrowUpRight, BadgeCheck, Check, Copy, FileJson } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import proof from "../public/registration-721.json";
import deployment from "../public/deployment-721.json";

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
      <div><span>Verified at block {deployment.finalized_block.toLocaleString("en-US")}</span>
        <strong>Owner permit {deployment.owner_validator_permit?"granted":"pending"}</strong></div>
      <a className="action" href="/deployment-721.json" download><FileJson size={15} aria-hidden/> Deployment JSON</a>
    </div>}
    <div className="registration-hash">
      <input ref={hash} aria-label="Registration extrinsic hash" value={proof.extrinsic_hash} readOnly
        onFocus={event=>event.currentTarget.select()}/>
      <button className="action" onClick={copyHash} type="button" aria-live="polite">
        {copyState==="Copied"?<Check size={14} aria-hidden/>:<Copy size={14} aria-hidden/>}{copyState}
      </button>
    </div>
  </section>;
}
