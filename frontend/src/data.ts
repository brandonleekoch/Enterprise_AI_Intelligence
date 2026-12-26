import {
  FileText,
  ArrowLeftRight,
  Database,
  Headphones,
  ShieldCheck,
  ChartColumn,
  LayoutDashboard,
  Boxes,
  Workflow,
  ChartNoAxesCombined,
  Coins,
  ShieldAlert,
  Activity,
  Sparkles,
} from "lucide-react";
export const pages = [
  "Command Center",
  "Agent Intelligence",
  "Workflow Intelligence",
  "Performance Analytics",
  "Financial Intelligence",
  "Governance & Risk",
  "System Health",
  "Executive AI Assistant",
];
export const icons = [
  LayoutDashboard,
  Boxes,
  Workflow,
  ChartNoAxesCombined,
  Coins,
  ShieldAlert,
  Activity,
  Sparkles,
];
export const paths = [
  "home",
  "agents",
  "workflows",
  "analytics",
  "finance",
  "governance",
  "health",
  "assistant",
];
export const configs: Record<string, string> = {
  stress: "Stress benchmark",
  baseline: "Baseline",
  rag: "RAG-enabled",
  coordinated: "Coordinated RAG",
};
export const info: Record<string, [string, typeof FileText, string, string]> = {
  invoice: [
    "Invoice",
    FileText,
    "#36d7fa",
    "Match purchase orders, quantities and payment terms.",
  ],
  reconcile: [
    "Reconciliation",
    ArrowLeftRight,
    "#9d98ff",
    "Reconcile payments, transactions and settlement adjustments.",
  ],
  quality: [
    "Data Quality",
    Database,
    "#57adff",
    "Check schema, missing fields and record relationships.",
  ],
  support: [
    "Customer Support",
    Headphones,
    "#31d8be",
    "Classify tickets, prioritize incidents and check service levels.",
  ],
  compliance: [
    "Compliance",
    ShieldCheck,
    "#ff6778",
    "Review documented approvals and OPS-1 exceptions.",
  ],
  report: [
    "Reporting",
    ChartColumn,
    "#f4b657",
    "Calculate workload, throughput and rework indicators.",
  ],
};
export const roles = Object.keys(info);
export type Value = number | string | boolean | null;
export type Cell = {
  tool: string;
  metric: string;
  value: Value;
  subject: string;
  source: string;
  unit: string;
  n: number | null;
  kind: string;
};
export type Source = {
  period: string;
  configuration: string;
  version: string;
  as_of: string;
  assumptions: string;
  limitation: string;
  benchmarks: string[];
};
type Rate = {
  numerator: number;
  denominator: number;
  value: number | null;
  ci?: number[];
  method: string;
};
type Distribution = {
  n: number;
  min: number;
  max: number;
  median: number;
  mean: number;
  percentiles: Record<string, number>;
};
export type Group = {
  department: string;
  version: string;
  pass_rate: number;
  passed: number;
  dimensions: Record<string, number>;
  costs: Record<string, string>;
  stats: {
    clusters: number;
    precision: Rate;
    recall: Rate;
    f1: Rate;
    rates: Record<string, Rate>;
    distribution: Record<string, Distribution>;
  };
};
export type Graph = {
  label: string;
  critical: boolean;
  reviews: number;
  score: number;
  cost: string;
  evaluation: string;
  status: string;
  nodes: {
    role: string;
    requires: string[];
    handoffs: string[];
    status: string;
  }[];
};
type Health = {
  as_of: string;
  sample: number;
  health: string;
  alerts: string[];
  metrics: Record<
    string,
    {
      n: number;
      good: number;
      target: number;
      value: number;
      status: string;
      budget_remaining: number;
    }
  >;
  totals: Record<string, { sum: number; mean: number; reported: number }>;
};
export type Data = {
  comparison: {
    latency: { adjusted_p: number; ci: number[]; independent_units: number[] };
  };
  catalog: { sources: Record<string, Source>; rows: Record<string, Cell[]> };
  samples: Record<string, { groups: Record<string, Group>; graphs: Graph[] }>;
  telemetry: Health;
  illustration: {
    series: { day: string; accuracy: number; latency: number; mix: number }[];
    alerts: number;
    anomalies: { day: string; metric: string }[];
  };
};
export type Props = {
  data: Data;
  scope: string;
  groups: Record<string, Group>;
  get: (metric: string, subject?: string) => Value;
  filter: string;
  setFilter: (v: string) => void;
};
export const fmt = (x: Value, unit = "") =>
  x == null
    ? "Unavailable"
    : typeof x === "boolean"
      ? x
        ? "Yes"
        : "No"
      : isNaN(Number(x))
        ? String(x).replaceAll("_", " ")
        : unit === "ratio"
          ? (Number(x) * 100).toLocaleString("en-US", {
              maximumFractionDigits: 2,
            }) + "%"
          : Number(x).toLocaleString("en-US", {
              maximumFractionDigits: 2,
              ...(unit === "USD" ? { style: "currency", currency: "USD" } : {}),
            }) + (unit === "ms" ? " ms" : "");
export const pct = (x: Value) => fmt(x, "ratio"),
  usd = (x: Value) => fmt(x, "USD");
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api/v1/" + path,
    body
      ? {
          signal: AbortSignal.timeout(12000),
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : { signal: AbortSignal.timeout(12000) },
  );
  if (!response.ok) throw Error("Unavailable");
  return response.json();
}
export const go = (path: string) => {
  location.hash = path;
};
