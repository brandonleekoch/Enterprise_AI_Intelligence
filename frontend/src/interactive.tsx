import { useEffect, useState } from "react";
import {
  Sparkles,
  ArrowUpRight,
  Send,
  RotateCcw,
  Wallet,
  SlidersHorizontal,
  ChartLine,
  ChartColumn,
} from "lucide-react";
import {
  api,
  fmt,
  usd,
  pct,
  go,
  type Props,
  type Source,
  type Cell,
} from "./data";
import { Panel, Chart, Tag, Bars } from "./visual";
import { Metrics, Tiles } from "./sections";
type Answer = {
  plan: { scope: object; intent: string };
  status: string;
  claims: Cell[];
  sources: Record<string, Source>;
  limitations: string[];
  recommendations: {
    priority: string;
    subject: string;
    action: string;
    evidence: string[];
  }[];
  highlights: string[];
  references: string[];
};
const questions = [
  "How are our AI agents performing?",
  "What is preventing compliance deployment?",
  "Which agents are underperforming?",
  "Where should leadership prioritize improvement?",
  "Which agents provide the greatest economic value?",
  "How does RAG compare with baseline performance?",
  "What are our most significant operational risks?",
  "How much operational capacity could we recover?",
];
function ResponseView({ answer: a }: { answer: Answer }) {
  const facts = a.highlights.map((r) => a.claims[a.references.indexOf(r)]);
  const rec = a.recommendations[0];
  const scores = a.claims.filter(
    (c) =>
      c.metric === "mean_score" &&
      c.subject !== "portfolio" &&
      !c.subject.endsWith("workflows"),
  );
  return (
    <div role="region" aria-label="Executive response" className="answer">
      <Tag neutral>
        {a.status} · {a.plan.intent}
      </Tag>
      {rec && (
        <p>
          <b>
            {rec.subject} · {rec.priority}
          </b>{" "}
          — {rec.action}{" "}
          <small>
            {rec.evidence
              .map((e) => "[" + (1 + a.references.indexOf(e)) + "]")
              .join(" ")}
          </small>
        </p>
      )}
      {facts.map((c) => (
        <div key={a.references[a.claims.indexOf(c)]} className="fact">
          <span>
            {c.subject} · {c.metric.replaceAll("_", " ")}
          </span>
          <b>
            {fmt(c.value, c.unit)} <small>[{1 + a.claims.indexOf(c)}]</small>
          </b>
        </div>
      ))}
      {scores.length > 1 && (
        <Bars
          rows={scores.map((c) => [
            c.subject,
            Number(c.value),
            fmt(c.value) + " [" + (a.claims.indexOf(c) + 1) + "]",
          ])}
        />
      )}
      {a.limitations.map((l) => (
        <p key={l}>{l}</p>
      ))}
      {a.claims.length > 0 && (
        <>
          <details>
            <summary>Evidence and measures ({a.claims.length})</summary>
            {Object.entries(a.sources).map(([k, s]) => (
              <p key={k}>
                {s.configuration} · {s.version} · {s.period} · {k.slice(0, 12)}
                <br />
                {s.assumptions} {s.limitation}
              </p>
            ))}
            {a.claims.map((c, i) => (
              <p key={i}>
                [{i + 1}] {c.subject} · {c.metric} · {fmt(c.value, c.unit)}{" "}
                {c.unit} · n {c.n ?? "—"} · {c.source.slice(0, 12)}
              </p>
            ))}
          </details>
          {a.recommendations.length > 1 && (
            <details>
              <summary>Additional recommendations</summary>
              {a.recommendations.slice(1).map((x) => (
                <p key={x.action}>
                  {x.subject} · {x.action}{" "}
                  {x.evidence
                    .map((e) => "[" + (1 + a.references.indexOf(e)) + "]")
                    .join(" ")}
                </p>
              ))}
            </details>
          )}
        </>
      )}
    </div>
  );
}
export function Assistant({
  scope,
  compact = false,
}: Props & { compact?: boolean }) {
  const [text, set] = useState(""),
    [history, save] = useState<{ q: string; a: Answer }[]>([]),
    [pending, busy] = useState(false),
    [error, err] = useState("");
  async function ask(q: string) {
    if (!q.trim() || pending) return;
    set("");
    busy(true);
    err("");
    const fresh = history.length === 4 ? [] : history,
      last = fresh.at(-1)?.a;
    const standalone =
      /baseline|rag\b|stress|coordinated|forecast|scenario|\broi\b|payback/i.test(
        q,
      );
    try {
      const a = await api<Answer>("questions", {
        turn: fresh.length,
        previous: standalone
          ? null
          : last?.claims.length
            ? last.plan.scope
            : null,
        query: {
          question: q,
          scope: standalone || last?.claims.length ? {} : { cohort: scope },
        },
      });
      save([...fresh, { q, a }]);
    } catch {
      err("The assistant is unavailable. Retry shortly.");
    } finally {
      busy(false);
    }
  }
  return (
    <Panel
      cls="assistant"
      title="Executive AI Assistant"
      icon={Sparkles}
      action={
        <>
          {history.length > 0 && (
            <button
              disabled={pending}
              aria-label="Reset conversation"
              onClick={() => save([])}
            >
              <RotateCcw />
            </button>
          )}
          {compact ? (
            <button aria-label="Open assistant" onClick={() => go("assistant")}>
              <ArrowUpRight />
            </button>
          ) : (
            <Tag neutral>Mock · {history.length}/4</Tag>
          )}
        </>
      }
    >
      {!compact && (
        <p>
          Read-only analytical questions · Four turns per context · Explicit
          comparison questions use matched cohorts.
        </p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(text);
        }}
      >
        <input
          maxLength={512}
          aria-label="Executive question"
          placeholder="Ask about your AI operations…"
          value={text}
          onChange={(e) => set(e.target.value)}
        />
        <button
          className="primary"
          aria-label="Send question"
          disabled={pending || !text.trim()}
        >
          <Send />
        </button>
      </form>
      <div aria-live="polite">
        {error}
        {pending && "Checking approved evidence…"}
        {[...history].reverse().map(({ q, a }, i) => (
          <div key={i}>
            <h3>{q}</h3>
            <ResponseView answer={a} />
          </div>
        ))}
      </div>
      {!pending && !history.length && (
        <div className="suggest">
          {questions.slice(0, compact ? 2 : 8).map((q) => (
            <button key={q} onClick={() => ask(q)}>
              {q}
              <ArrowUpRight />
            </button>
          ))}
        </div>
      )}
      {history.length === 4 && <p>The next question starts a new context.</p>}
    </Panel>
  );
}
type Model = {
  loaded_roi: string | null;
  operating_roi: string | null;
  npv: string;
  irr_annual: string | null;
  payback_month: number | null;
  tco: string;
  monthly: {
    cumulative: string;
    discounted_balance: string;
    month: string;
    break_even_attempts: string | null;
  }[];
};
type Scenario = {
  inputs: Record<string, string>;
  results: Record<"base" | "conservative" | "aggressive", Model> & {
    sensitivity: {
      parameter: string;
      value: object | string;
      delta_npv: string;
    }[];
  };
};
const labels: Record<string, string> = {
  volume: "Monthly tasks",
  eligibility: "Eligible share",
  adoption: "Adoption",
  success: "Verified success",
  hourly: "Labor $/hour",
  manual_minutes: "Manual minutes",
  oversight: "Oversight minutes",
  inference: "Inference $/task",
  infrastructure: "Infrastructure $/mo",
  development: "Development $",
  discount: "Discount rate",
  realization: "Realization",
};
const rates = ["eligibility", "adoption", "success", "discount", "realization"];
export function Finance({
  inputs,
  save,
  groups,
  get,
}: Props & {
  inputs: Record<string, number>;
  save: (v: Record<string, number>) => void;
}) {
  const [result, update] = useState<Scenario>(),
    [err, error] = useState(false),
    [mode, pick] = useState<"base" | "conservative" | "aggressive">("base"),
    [series, toggle] = useState<"cumulative" | "discounted_balance">(
      "cumulative",
    );
  useEffect(() => {
    let live = true;
    error(false);
    update(undefined);
    api<Scenario>("scenarios", inputs)
      .then((x) => {
        if (live) update(x);
      })
      .catch(() => {
        if (live) error(true);
      });
    return () => {
      live = false;
    };
  }, [inputs]);
  const c = groups.portfolio.costs;
  const model = result?.results[mode];
  return (
    <>
      <Tiles
        rows={[
          ["Operating cost", usd(get("operating_cost"))],
          ["Benchmark TCO", usd(get("tco"))],
          ["Per verified productive task", usd(get("cost_per_productive"))],
          ["Capacity value", usd(get("capacity_value"))],
        ]}
      />
      <details className="panel">
        <summary>Benchmark cost allocation and productivity</summary>
        <Metrics
          rows={[
            ["Allocated fixed", usd(c.allocated_fixed)],
            ["Allocated investment", usd(c.allocated_initial)],
            ["Per attempted task", usd(c.cost_per_attempt)],
            ["Quality-adjusted rate", pct(c.quality_adjusted_rate)],
            ["Recovered capacity", fmt(get("net_capacity")) + " hours"],
            ["Operating ROI", pct(c.operating_roi)],
            ["Loaded ROI", pct(get("loaded_roi"))],
          ]}
        />
      </details>
      {err ? (
        <button onClick={() => save({})}>Scenario unavailable · Reset</button>
      ) : !result || !model ? (
        <p role="status">Calculating scenarios…</p>
      ) : (
        <>
          <div className="model">
            <Panel title="Scenario inputs" icon={SlidersHorizontal}>
              <p>Fractions from 0 to 1. Changes apply on recalculation.</p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  save(
                    Object.fromEntries(
                      Array.from(new FormData(e.currentTarget), ([k, v]) => [
                        k,
                        Number(v),
                      ]),
                    ),
                  );
                }}
              >
                {Object.entries(labels).map(([k, l]) => (
                  <label key={k}>
                    {l}
                    <input
                      type="number"
                      required
                      min="0"
                      max={rates.includes(k) ? 1 : 100000000}
                      step="0.0001"
                      name={k}
                      defaultValue={Number(result.inputs[k])}
                    />
                  </label>
                ))}
                <button className="primary">Recalculate</button>
                <button type="button" onClick={() => save({})}>
                  Reset
                </button>
              </form>
            </Panel>
            <div className="stack">
              <Panel
                title="36-month forecast"
                icon={ChartLine}
                action={
                  <select
                    aria-label="Scenario"
                    value={mode}
                    onChange={(e) => pick(e.target.value as typeof mode)}
                  >
                    <option>base</option>
                    <option>conservative</option>
                    <option>aggressive</option>
                  </select>
                }
              >
                <Tiles
                  rows={[
                    ["Loaded ROI", pct(model.loaded_roi)],
                    ["NPV", usd(model.npv)],
                    [
                      "Payback",
                      model.payback_month
                        ? "Month " + model.payback_month
                        : "Not reached",
                    ],
                  ]}
                />
                <select
                  aria-label="Projection"
                  onChange={(e) => toggle(e.target.value as typeof series)}
                  value={series}
                >
                  <option value="cumulative">Cumulative economic value</option>
                  <option value="discounted_balance">Discounted balance</option>
                </select>
                <Chart
                  unit="USD"
                  values={model.monthly.map((m) => Number(m[series]))}
                  labels={model.monthly.map((m) => m.month)}
                />
                <Metrics
                  rows={[
                    ["Annual IRR", pct(model.irr_annual)],
                    ["Operating ROI", pct(model.operating_roi)],
                    [
                      "First-month break-even attempts",
                      fmt(model.monthly[0].break_even_attempts),
                    ],
                    ["TCO", usd(model.tco)],
                  ]}
                />
              </Panel>
            </div>
          </div>
          <div className="double">
            <Panel title="Modeled ROI comparison" icon={Wallet}>
              <Metrics
                rows={(["conservative", "base", "aggressive"] as const).map(
                  (k) => [k, pct(result.results[k].loaded_roi)],
                )}
              />
              <p>
                Illustrative economic value only. No realized cash savings.
                Investment includes $15,000 for integration and training.
              </p>
            </Panel>
            <Panel title="NPV sensitivity" icon={ChartColumn}>
              <small>Largest changes under ±20% input variations</small>
              <Bars
                rows={result.results.sensitivity
                  .slice(0, 4)
                  .map((x, i) => [
                    x.parameter +
                      " · " +
                      (typeof x.value === "string"
                        ? fmt(x.value)
                        : "adjusted") +
                      " (#" +
                      (i + 1) +
                      ")",
                    Math.abs(
                      +x.delta_npv / +result.results.sensitivity[0].delta_npv,
                    ) * 100 || 0,
                    usd(x.delta_npv),
                    +x.delta_npv < 0 ? "var(--red)" : undefined,
                  ])}
              />
            </Panel>
          </div>
        </>
      )}
    </>
  );
}
