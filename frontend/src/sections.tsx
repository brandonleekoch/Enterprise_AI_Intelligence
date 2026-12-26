import { useState, useEffect } from "react";
import {
  Activity,
  ShieldCheck,
  ChartColumn,
  Workflow,
  Wallet,
  Boxes,
  Clock3,
  ShieldAlert,
  ChartLine,
  ArrowRight,
  Database,
  CheckCircle,
} from "lucide-react";
import { info, roles, pct, usd, fmt, go, type Props, type Value } from "./data";
import { Panel, Tag, IconBox, Bars, Chart } from "./visual";
export function Metrics({ rows }: { rows: [string, Value][] }) {
  return (
    <dl>
      {rows.map(([k, v]) => (
        <div key={k}>
          <dt>{k.replaceAll("_", " ")}</dt>
          <dd>{typeof v === "string" ? v : fmt(v)}</dd>
        </div>
      ))}
    </dl>
  );
}
export function Tiles({ rows }: { rows: [string, Value][] }) {
  return (
    <div className="tiles">
      {rows.map(([k, v]) => (
        <div className="panel" key={k}>
          <small>{k}</small>
          <b>{v ?? "Unavailable"}</b>
        </div>
      ))}
    </div>
  );
}
export function Agents({ get, groups, role, scope }: Props & { role: string }) {
  const [search, set] = useState(""),
    [sort, order] = useState("Name"),
    [filter, select] = useState("All statuses");
  const list = roles
    .filter(
      (r) =>
        (info[r][0] + groups[r].department + info[r][3])
          .toLowerCase()
          .includes(search.toLowerCase()) &&
        (filter === "All statuses" ||
          groups[r].pass_rate < 1 === (filter === "Critical")),
    )
    .sort((a, b) =>
      sort === "Name"
        ? info[a][0].localeCompare(info[b][0])
        : sort === "Score"
          ? Number(get("mean_score", a)) - Number(get("mean_score", b))
          : Number(get("operating_cost", b)) - Number(get("operating_cost", a)),
    );
  if (role) {
    const g = groups[role],
      c = g.costs,
      v = (k: string) => get(k, role);
    return (
      <>
        <a href="#agents">← All agents</a>
        <Tiles
          rows={[
            [g.department, "v" + g.version],
            ["Tasks", v("volume")],
            ["Mean score", fmt(v("mean_score")) + " / 100"],
            ["Independent pass", pct(g.pass_rate)],
            ["Critical errors", v("critical_count")],
          ]}
        />
        <div className="double">
          <Panel title="Evaluation dimensions" icon={ChartColumn}>
            <Bars
              rows={Object.entries(g.dimensions).map(([k, v]) => [
                k,
                v * 100,
                pct(v),
              ])}
            />
            <p>Independent rubric · {g.stats.clusters} connected groups</p>
          </Panel>
          <Panel title="Task economics" icon={Wallet}>
            <Metrics
              rows={[
                ["Variable cost", usd(v("operating_cost"))],
                ["Per attempt", usd(c.cost_per_attempt)],
                ["Per completion", usd(c.cost_per_completion)],
                ["Per productive task", usd(v("cost_per_productive"))],
                ["Capacity value", usd(v("capacity_value"))],
                ["Quality-adjusted rate", pct(c.quality_adjusted_rate)],
              ]}
            />
          </Panel>
        </div>
        <Panel title="Deployment controls" icon={ShieldCheck}>
          <Metrics
            rows={[
              ["Model", "ops-sim-v1 · mock"],
              ["Lifecycle", v("lifecycle")],
              ["Eligible", v("eligible")],
              ["Registry blockers", fmt(v("deployment_blocks"))],
            ]}
          />
          <p>
            {role === "compliance" && scope === "stress"
              ? "Historical stress case · A missing receipt masked an unauthorized approval. Deployment remains on hold."
              : "Check cost attribution and complete the approval process before deployment."}
          </p>
        </Panel>
      </>
    );
  }
  return (
    <>
      <div className="filters">
        <input
          placeholder="Search agents or departments"
          aria-label="Search agents"
          value={search}
          onChange={(e) => set(e.target.value)}
        />
        <select
          aria-label="Status"
          value={filter}
          onChange={(e) => select(e.target.value)}
        >
          {["All statuses", "Passing", "Critical"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <select
          aria-label="Sort"
          value={sort}
          onChange={(e) => order(e.target.value)}
        >
          {["Name", "Score", "Cost"].map((x) => (
            <option key={x} value={x}>
              Sort by {x}
            </option>
          ))}
        </select>
      </div>
      <div className="triple">
        {list.map((r) => (
          <Panel
            key={r}
            title={info[r][0]}
            icon={info[r][1]}
            action={
              <Tag bad={groups[r].pass_rate < 1}>
                {groups[r].pass_rate < 1 ? "Critical" : "Passing"}
              </Tag>
            }
          >
            <b>{groups[r].department}</b>
            <p>{info[r][3]}</p>
            <Metrics
              rows={[
                ["Tasks", get("volume", r)],
                ["Score", get("mean_score", r)],
                ["Accuracy", pct(get("accuracy", r))],
                ["Reliability", pct(get("completed", r))],
                ["Critical errors", get("critical_count", r)],
                ["Operating cost", usd(get("operating_cost", r))],
                ["Deployment eligible", get("eligible", r)],
              ]}
            />
            <p>Testing · ops-sim-v1</p>
            <a href={"#agents/" + r}>View profile →</a>
          </Panel>
        ))}
      </div>
      {!list.length && <p>No matching agents.</p>}
    </>
  );
}
export function Workflows({ data, scope }: Props) {
  const graphs = data.samples[scope].graphs;
  const [key, set] = useState(
      graphs.find((g) => g.critical)?.label || graphs[0]?.label,
    ),
    [role, pick] = useState("compliance");
  const g = graphs.find((g) => g.label === key);
  if (!g)
    return (
      <Panel icon={Workflow} title="Standalone benchmark">
        No workflows in this sample. Choose Stress benchmark or Coordinated RAG.
      </Panel>
    );
  const step = g.nodes.find((n) => n.role === role)!;
  return (
    <>
      <div className="filters">
        <select
          aria-label="Workflow"
          value={key}
          onChange={(e) => set(e.target.value)}
        >
          {graphs.map((x) => (
            <option key={x.label} value={x.label}>
              Enterprise · {x.label} {x.critical ? "· Critical" : ""}
            </option>
          ))}
        </select>
        <Tag bad={g.critical}>
          {g.critical ? "Critical evaluation failure" : "Independent pass"}
        </Tag>
      </div>
      <Tiles
        rows={[
          ["Execution", g.status],
          ["Independent score", g.score],
          ["Human decisions", g.reviews],
          ["Variable cost", usd(g.cost)],
        ]}
      />
      <Panel title="Recorded dependencies" icon={Workflow}>
        <p>
          LangGraph · Select a step to inspect its handoffs. Arrows show
          required predecessors.
        </p>
        {g.nodes.map((n) =>
          n.requires.map((r) => (
            <div className="edge" key={n.role + r}>
              {[r, n.role].map((v, i) => (
                <div key={v}>
                  {i === 1 && <ArrowRight />}
                  <button
                    className={v === role ? "chosen" : ""}
                    onClick={() => pick(v)}
                  >
                    <IconBox role={v} />
                    <span>
                      {info[v][0]}
                      <small>{g.nodes.find((a) => a.role === v)?.status}</small>
                    </span>
                  </button>
                </div>
              ))}
            </div>
          )),
        )}
        <Metrics
          rows={[
            ["Selected", info[role][0]],
            [
              "Requires",
              step.requires.map((r) => info[r][0]).join(", ") || "Independent",
            ],
            [
              "Handoff to",
              step.handoffs.map((r) => info[r][0]).join(", ") ||
                "No downstream handoff",
            ],
            [
              "Failed executions",
              g.nodes.filter((n) => n.status === "failed").length,
            ],
          ]}
        />
        {g.critical && (
          <p className="danger">
            The missed compliance violation gated the parent despite successful
            execution. Child and workflow totals overlap.
          </p>
        )}
      </Panel>
    </>
  );
}
export function Analytics({
  filter,
  setFilter,
  groups,
  get,
  data,
  scope,
}: Props) {
  const [metric, change] = useState("accuracy"),
    [trend, switchTo] = useState<"accuracy" | "latency" | "mix">("accuracy");
  const latency = data.comparison.latency;
  const { stats } = groups[filter],
    x = stats.rates[metric],
    d = data.illustration;
  const choices = roles.filter((r) => filter === "portfolio" || r === filter);
  const [model, pickModel] = useState("all"),
    [day, pickDay] = useState("");
  const period =
    data.catalog.sources[data.catalog.rows[scope][0].source].period;
  const filters = (
    <div className="filters">
      <select
        aria-label="Agent"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
      >
        <option value="portfolio">All agents</option>
        {roles.map((r) => (
          <option key={r} value={r}>
            {info[r][0]}
          </option>
        ))}
      </select>
      <select
        aria-label="Department"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
      >
        <option value="portfolio">All departments</option>
        {roles.map((r) => (
          <option value={r} key={r}>
            {groups[r].department}
          </option>
        ))}
      </select>
      <select
        aria-label="Model"
        value={model}
        onChange={(e) => pickModel(e.target.value)}
      >
        <option value="all">All models</option>
        <option>ops-sim-v1</option>
      </select>
      <input
        aria-label="Reporting day"
        type="date"
        value={day}
        onChange={(e) => pickDay(e.target.value)}
      />
      <small>
        {period.slice(0, 10)} ·{" "}
        {data.samples[scope].graphs.length
          ? "Enterprise workflow"
          : "Standalone"}{" "}
        · ops-sim-v1
      </small>
    </div>
  );
  if (day && !period.startsWith(day))
    return (
      <>
        {filters}
        <p>
          No complete cohort on this date. Clear the date to restore the
          approved period.
        </p>
      </>
    );
  return (
    <>
      {filters}
      <Tiles
        rows={[
          ["Precision", pct(stats.precision.value)],
          ["Recall", pct(stats.recall.value)],
          ["Coverage", pct(get("coverage", filter))],
          ["Independent groups", stats.clusters],
          ["Critical errors", get("critical_count", filter)],
        ]}
      />
      <div className="double">
        <Panel
          title="Performance comparison"
          icon={ChartColumn}
          action={
            <select
              aria-label="Metric"
              value={metric}
              onChange={(e) => change(e.target.value)}
            >
              {Object.keys(stats.rates).map((m) => (
                <option key={m} value={m}>
                  {m === "completed" ? "Reliability" : m}
                </option>
              ))}
            </select>
          }
        >
          <Bars
            rows={choices.map((r) => {
              const v = groups[r].stats.rates[metric].value;
              return [info[r][0], Number(v) * 100, pct(v)];
            })}
          />
          <p>
            Precision {stats.precision.numerator}/{stats.precision.denominator}{" "}
            · Recall {stats.recall.numerator}/{stats.recall.denominator}
          </p>
          <p>
            {x.numerator} / {x.denominator} · 95% interval{" "}
            {x.ci ? x.ci.map(pct).join(" – ") : "unavailable"} · {x.method}
          </p>
        </Panel>
        <Panel icon={Clock3} title="Observed distributions">
          {Object.entries(stats.distribution)
            .filter(([k]) => ["score", "latency"].includes(k))
            .map(([k, v]) => (
              <div key={k}>
                <b>{k === "score" ? "Score · points" : "Latency · ms"}</b>
                <Metrics
                  rows={[
                    [
                      "Minimum / median / maximum",
                      [v.min, v.median, v.max].map((x) => fmt(x)).join(" / "),
                    ],
                    [
                      "P25 / P75 / P95",
                      ["p25", "p75", "p95"]
                        .map((n) => fmt(v.percentiles[n]))
                        .join(" / "),
                    ],
                  ]}
                />
              </div>
            ))}
          <p>
            One reporting day. Insufficient data for a historical regression
            conclusion.
          </p>
        </Panel>
      </div>
      <div className="double">
        <Panel
          title="Illustrative monitoring"
          icon={ChartLine}
          action={
            <select
              aria-label="Simulation metric"
              value={trend}
              onChange={(e) => switchTo(e.target.value as typeof trend)}
            >
              <option>accuracy</option>
              <option>latency</option>
              <option>mix</option>
            </select>
          }
        >
          <Chart
            values={d.series.map((x) => x[trend])}
            labels={d.series.map((x) => x.day)}
            unit={trend === "latency" ? "ms" : "ratio"}
          />
          <p>
            Injected scenario · {d.alerts} alerts.{" "}
            {d.anomalies
              .map((a) => a.day + " " + a.metric + " anomaly")
              .join(", ")}
            . Task mix also changes.
          </p>
        </Panel>
        <Panel title="Matched baseline → RAG" icon={Boxes}>
          <Metrics
            rows={data.catalog.rows["baseline+rag"].map((c) => [
              c.metric,
              fmt(c.value, c.unit),
            ])}
          />
          <p>
            Separate portfolio comparison ·{" "}
            {data.samples.baseline.groups.portfolio.stats.distribution.score.n}{" "}
            tasks, {latency.independent_units[0]} groups. Latency Holm p ={" "}
            {latency.adjusted_p.toPrecision(3)}. The 95% interval of{" "}
            {latency.ci.map((v) => fmt(v)).join("–")} ms spans the 50 ms
            practical threshold. Constant scores cannot demonstrate superiority.
          </p>
        </Panel>
      </div>
    </>
  );
}
export function Governance({ get }: Props) {
  return (
    <>
      <div className="alert">
        <ShieldAlert />
        <div>
          <b>Critical · Compliance deployment on hold</b>
          <p>
            The stress review missed an unauthorized approval with a missing
            receipt. One workflow inherited the failure. Keep deployment blocked
            and independently retest the control.
          </p>
          <a href="#agents/compliance">Review compliance profile →</a>
        </div>
      </div>
      <Tiles
        rows={[
          ["Open incidents", get("open_incidents", "enterprise")],
          ["Pending approvals", get("pending_approvals", "enterprise")],
          ["Policy denials", get("policy_denials", "enterprise")],
          ["Critical agents", get("critically_blocked_agents", "enterprise")],
        ]}
      />
      <Panel title="Agent registry" icon={ShieldCheck}>
        {roles.map((r) => (
          <button
            key={r}
            className="registry"
            onClick={() => go("agents/" + r)}
          >
            <IconBox role={r} />
            <b>{info[r][0]}</b>
            <small>{fmt(get("deployment_blocks", r))}</small>
            <Tag neutral>{String(get("lifecycle", r))}</Tag>
            <Tag bad={!get("eligible", r)}>
              {get("eligible", r) ? "Eligible" : "Restricted"}
            </Tag>
          </button>
        ))}
      </Panel>
      <div className="double">
        <Panel title="Policy and assurance" icon={CheckCircle}>
          <p>
            OPS-1 · Read-only actions. Independent evaluation and lifecycle
            approval are required. Critical failures prevent deployment.
          </p>
          <Tag>Audit chain checked at publication</Tag>
        </Panel>
        <Panel title="Financial guardrail" icon={Wallet}>
          <p>
            The hypothetical base forecast returns {pct(get("roi", "base"))}{" "}
            ROI. A favorable forecast provides no deployment authority. Resolve
            compliance failures first.
          </p>
        </Panel>
      </div>
    </>
  );
}

export function Health({ data, scope }: Props) {
  const [ready, set] = useState("Checking…");
  useEffect(() => {
    fetch("/ready", { signal: AbortSignal.timeout(12000) })
      .then((r) => set(r.ok ? "Ready" : "Unavailable"))
      .catch(() => set("Unavailable"));
  }, []);
  const t = data.telemetry;
  return (
    <>
      <Tiles
        rows={[
          ["Demo API now", ready],
          ["Historical health", t.health],
          ["Executions", t.sample],
          ["Mock tokens", t.totals.tokens.sum],
          ["Retries", t.totals.retries.sum],
        ]}
      />
      <div className="double">
        <Panel title="Recorded service indicators" icon={Activity}>
          <Bars
            rows={Object.entries(t.metrics).map(([k, v]) => [
              k.replaceAll("_", " "),
              100 * v.value,
              pct(v.value),
              v.status === "degraded" ? "var(--red)" : undefined,
            ])}
          />
          <p>
            24-hour registry window frozen {t.as_of.slice(0, 16)} UTC. Includes
            executions beyond the benchmark selection.
          </p>
        </Panel>
        <Panel title="Historical usage" icon={Database}>
          <Metrics
            rows={[
              ["Mean latency", fmt(t.totals.latency_ms.mean, "ms")],
              ["Mean retrieval latency", fmt(t.totals.retrieval_ms.mean, "ms")],
              ["Retrieval traces", t.totals.retrieval_ms.reported],
              ["Mock requests", t.totals.requests.sum],
              [
                "Selected workflow reviews",
                data.samples[scope].graphs.reduce((a, g) => a + g.reviews, 0),
              ],
              ["Alerts", t.alerts.join(", ").replaceAll("_", " ")],
            ]}
          />
        </Panel>
      </div>
      <Panel title="Service objectives" icon={ShieldCheck}>
        <p>
          Illustrative targets · good events / eligible events · remaining error
          budget in events
        </p>
        <Metrics
          rows={Object.entries(t.metrics).map(([k, v]) => [
            k,
            pct(v.target) +
              " · " +
              v.good +
              "/" +
              v.n +
              " · " +
              fmt(v.budget_remaining),
          ])}
        />
      </Panel>
    </>
  );
}
