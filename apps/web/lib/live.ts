import { LIVE_ORIGIN } from "./live-origin";

export const contributionKeys = ["cost", "peak", "robustness", "carbon", "battery", "latency"] as const;
export const rejectionReasons = {
  deadline: "The reply missed the deadline.",
  "protocol/horizon/status": "The challenge, schedule length or solver status failed validation.",
  "energy-balance": "Supply and demand did not balance.",
  "battery-soc": "Battery charge was outside its allowed range.",
  "battery-power": "Battery power exceeded its limit.",
  "battery-overlap": "The battery charged and discharged simultaneously.",
  "grid-overlap": "Imports and exports occurred simultaneously.",
  "grid-limit": "Grid flow exceeded its limit.",
  "ev-window": "EV charging exceeded the permitted rate or time window.",
  "flex-power": "Flexible demand exceeded its power limit.",
  "pv-curtailment": "Curtailment exceeded available generation.",
  "critical-load": "Critical demand went unmet.",
  "terminal-soc": "Final battery charge missed its target.",
  "ev-departure": "EV energy at departure missed its target.",
  "terminal-flex": "Total flexible demand missed its target.",
  "unjustified-load-shedding": "Unserved load exceeded the allowed amount.",
};

export interface MinerScore {
  uid: 1 | 2;
  reward: number;
  latency_ms: number;
  valid: boolean;
  weight?: number;
}

export interface RankedMiner extends MinerScore {
  hotkey: string;
  session: string;
  strategy: string;
  weight: number;
  contributions?: Record<typeof contributionKeys[number], number>;
  violations?: (keyof typeof rejectionReasons)[];
}

export interface ScoredRound<T extends MinerScore = MinerScore> {
  block: number;
  evaluated_at: number;
  verified_replies: number;
  miners: T[];
  challenge_digest?: string;
}

export interface LiveSnapshot {
  schema: 1;
  netuid: 721;
  mode: "offchain-delegated";
  operator_count: 1;
  transport?: "public-https" | "private-asgi";
  chain_writes: false;
  interval_s: 180;
  server_time: number;
  status: "online" | "starting" | "paused" | "stale" | "expired";
  validator: {uid: 0; hotkey: string; session: string; permit: boolean | null; expires_at: number};
  last_round: ScoredRound<RankedMiner> | null;
  history: ScoredRound[];
}

const record = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;
const text = (value: unknown) => typeof value === "string" && value.length > 0 && value.length <= 128;
const timestamp = (value: unknown): value is number => typeof value === "number" && value > 0 && value < 1e11;
const fraction = (value: unknown): value is number => typeof value === "number" && value >= 0 && value <= 1;

function validDiagnostics({contributions, violations, reward, valid}: Record<string, unknown>) {
  if (contributions !== undefined) {
    if (!record(contributions) || Object.keys(contributions).length !== contributionKeys.length || !fraction(reward)) return false;
    const parts = contributionKeys.map(key => contributions[key]);
    if (!parts.every(fraction) || Math.abs(parts.reduce((sum, n) => sum + n, 0) - reward) > 1e-8) return false;
  }
  return violations === undefined || (Array.isArray(violations) && (!valid || violations.length === 0) &&
    violations.every(code => typeof code === "string" && Object.hasOwn(rejectionReasons, code)) &&
    new Set(violations).size === violations.length);
}

function scoredRound(value: unknown, full: boolean): value is ScoredRound {
  if (!record(value) || !Number.isSafeInteger(value.block) || Number(value.block) <= 0 ||
    !timestamp(value.evaluated_at) || value.verified_replies !== 2 ||
    (value.challenge_digest !== undefined && (typeof value.challenge_digest !== "string" ||
      !/^[0-9a-f]{64}$/.test(value.challenge_digest))) ||
    !Array.isArray(value.miners) || value.miners.length !== 2) return false;
  const miners: unknown[] = value.miners;
  if (!miners.every((miner): miner is MinerScore => record(miner) && (miner.uid === 1 || miner.uid === 2) &&
    typeof miner.valid === "boolean" && fraction(miner.reward) &&
    typeof miner.latency_ms === "number" && Number.isFinite(miner.latency_ms) && miner.latency_ms >= 0 &&
    ((miner.weight === undefined && !full) || fraction(miner.weight)) &&
    (miner.valid || (miner.reward === 0 && (miner.weight ?? 0) === 0)) &&
    (!full || (text(miner.strategy) && text(miner.hotkey) && text(miner.session) && validDiagnostics(miner))))) return false;
  const [a,b] = miners;
  if (a.uid === b.uid) return false;
  // Older history omitted both proposed weights. A partial pair is inconsistent.
  if (a.weight === undefined || b.weight === undefined) return a.weight === b.weight;
  const expected = a.reward > 0 || b.reward > 0 ? 1 : 0;
  return Math.abs(a.weight + b.weight - expected) <= 1e-8;
}

function consistentHistory(history: unknown, latest: unknown, serverTime: number) {
  if (!Array.isArray(history) || history.length > 60) return false;
  if (latest === null) return history.length === 0;
  if (!scoredRound(latest, true)) return false;

  let previous: ScoredRound | undefined;
  for (const round of history) {
    if (!scoredRound(round, false) || round.evaluated_at > serverTime ||
      (previous && (round.block <= previous.block || round.evaluated_at < previous.evaluated_at))) return false;
    previous = round;
  }
  if (!previous || previous.block !== latest.block || previous.evaluated_at !== latest.evaluated_at) return false;
  // The worker sorts the live rankings by reward and keeps history in collection order.
  return previous.miners.every(sample => {
    const miner = latest.miners.find(row => row.uid === sample.uid);
    return miner !== undefined && miner.reward === sample.reward &&
      (sample.weight === undefined || sample.weight === miner.weight) &&
      miner.latency_ms === sample.latency_ms && miner.valid === sample.valid;
  });
}

// This view accepts the delegated worker's public summaries only. Recorded
// scenarios and historical chain receipts have different provenance.
function snapshot(value: unknown): value is LiveSnapshot {
  if (!record(value) || value.schema !== 1 || value.netuid !== 721 ||
    value.mode !== "offchain-delegated" || value.chain_writes !== false || value.operator_count !== 1 ||
    value.interval_s !== 180 || !timestamp(value.server_time) ||
    (value.transport !== undefined && value.transport !== "public-https" && value.transport !== "private-asgi") ||
    typeof value.status !== "string" || !["online", "starting", "paused", "stale", "expired"].includes(value.status)) return false;
  const v = value.validator;
  return record(v) && v.uid === 0 && text(v.hotkey) && text(v.session) && timestamp(v.expires_at) &&
    (typeof v.permit === "boolean" || v.permit === null) &&
    consistentHistory(value.history, value.last_round, value.server_time);
}

function workerGet(path: "/v1/live" | "/health/monitor" | "/v1/continuity", signal: AbortSignal) {
  return fetch(LIVE_ORIGIN + path, {
    cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer",
    signal: AbortSignal.any([signal, AbortSignal.timeout(12_000)]),
  });
}

export async function loadContinuity(signal: AbortSignal) {
  const response=await workerGet("/v1/continuity",signal);
  if(!response.ok)return null;
  const info:unknown=await response.json();
  if(!record(info)||info.mode!=="offchain-delegated"||info.status!=="advisory-only"||
    info.scored!==false||info.chain_writes!==false||info.operator_count!==1||
    typeof info.block!=="number"||!Number.isSafeInteger(info.block)||info.block<=0||
    !timestamp(info.evaluated_at)||!timestamp(info.expires_at)||
    info.expires_at<=info.evaluated_at||info.expires_at-info.evaluated_at>300||
    !((info.uid===1&&info.strategy==="LinearDispatch")||(info.uid===2&&info.strategy==="PowerX")))return null;
  return {block:info.block, strategy:info.uid===1?"LinearDispatch":"PowerX",
    start:info.evaluated_at, expires:info.expires_at};
}

export async function loadLiveSnapshot(signal: AbortSignal) {
  const response = await workerGet("/v1/live", signal);
  if (!response.ok) throw new Error("Worker unavailable");
  const data: unknown = await response.json();
  if (!snapshot(data)) throw new Error("Invalid worker response");
  return data;
}

export type WorkerCheck = {
  status: "starting" | "pass" | "fail" | "stale";
  checkedAt: number | null;
};

export async function loadWorkerCheck(signal: AbortSignal): Promise<WorkerCheck> {
  const response = await workerGet("/health/monitor", signal);
  // A 503 from this endpoint can carry an actual measurement.
  if (response.status !== 200 && response.status !== 503) throw new Error("Monitor unavailable");
  const data: unknown = await response.json();
  if (!record(data) || data.source !== "worker-local" || data.interval_s !== 60 ||
    !Array.isArray(data.samples) || data.samples.length > 10 || response.ok !== (data.status === "pass"))
    throw new Error("Invalid monitor response");
  if (data.status === "starting" && !data.samples.length) return {status:"starting", checkedAt:null};
  const sample: unknown = data.samples.at(-1);
  if ((data.status !== "pass" && data.status !== "fail" && data.status !== "stale") ||
    !record(sample) || !timestamp(sample.checked_at) || !Number.isSafeInteger(sample.checked_at) ||
    (sample.status !== "pass" && sample.status !== "fail") ||
    (data.status !== "stale" && sample.status !== data.status) ||
    typeof sample.validator_ready !== "boolean" || !Array.isArray(sample.ready_miners) ||
    (sample.block === null ? sample.validator_ready : !Number.isSafeInteger(sample.block) || Number(sample.block) <= 0) ||
    !sample.ready_miners.every(uid => uid === 1 || uid === 2) ||
    new Set(sample.ready_miners).size !== sample.ready_miners.length ||
    (sample.status === "pass") !== (sample.validator_ready && sample.ready_miners.length === 2))
    throw new Error("Invalid monitor sample");
  return {status:data.status, checkedAt:sample.checked_at};
}

export function feedState(data: LiveSnapshot, now: number) {
  if (data.validator.expires_at <= now) return "expired";
  if (data.status !== "online") return data.status;
  if (!data.last_round) return "starting";
  if (now - data.last_round.evaluated_at >= 3 * data.interval_s) return "stale";
  return data.validator.permit === true ? "online" : "paused";
}
