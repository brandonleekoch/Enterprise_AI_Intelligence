import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  PanelLeft,
  Bell,
  Sun,
  Moon,
  Download,
  Layers,
  Clock3,
  FlaskConical,
  ArrowUpRight,
  ShieldAlert,
  ChevronRight,
  ShieldCheck,
  Boxes,
  Activity,
  TriangleAlert,
  Wallet,
  ChartColumn,
  Database,
  Workflow,
  ScanLine,
  LockKeyhole,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import {
  api,
  configs,
  go,
  icons,
  info,
  pages,
  paths,
  pct,
  roles,
  usd,
  fmt,
  type Data,
  type Props,
} from "./data";
import { Panel, Orbit, Bars } from "./visual";
import {
  Agents,
  Analytics,
  Workflows,
  Governance,
  Health,
  Metrics,
} from "./sections";
import { Assistant, Finance } from "./interactive";

function Home(p: Props) {
  const { get, groups, data, scope } = p,
    g = groups.portfolio;
  const kpis = [
    [
      "Operational agents",
      roles.length,
      "Registered in testing",
      Boxes,
      "agents",
      "cyan",
    ],
    [
      "Execution success",
      pct(get("completed")),
      fmt(get("volume")) + " tasks processed",
      Activity,
      "health",
      "green",
    ],
    [
      "Evaluation pass rate",
      pct(g.pass_rate),
      g.passed + " of " + get("volume") + " tasks passed",
      ShieldCheck,
      "analytics",
      "blue",
    ],
    [
      "Critical findings",
      fmt(get("critical_count")),
      "Independent evaluation",
      TriangleAlert,
      "governance",
      "red",
    ],
    [
      "Capacity value",
      usd(get("capacity_value")),
      fmt(get("net_capacity")) + " modeled hours",
      Wallet,
      "finance",
      "violet",
    ],
  ] as const;
  const graphs = data.samples[scope].graphs;
  return (
    <>
      <div className="kpis">
        {kpis.map(([name, value, detail, I, path, tone]) => (
          <button
            key={name}
            onClick={() => go(path)}
            className={"panel kpi " + tone}
          >
            <span>
              <I />
              {name}
            </span>
            <b>{value}</b>
            <small>{detail}</small>
          </button>
        ))}
      </div>
      <div className="hero">
        <Orbit {...p} />
        <div className="stack">
          <Panel
            icon={ShieldAlert}
            title="Priority insights"
            action={
              <button aria-label="View risks" onClick={() => go("governance")}>
                <ArrowUpRight />
              </button>
            }
          >
            <button className="insight" onClick={() => go("agents/compliance")}>
              <TriangleAlert />
              <div>
                <b>Compliance deployment blocked</b>
                <p>
                  A critical approval failure in the stress review requires
                  independent retesting.
                </p>
              </div>
              <ChevronRight />
            </button>
            <button className="insight" onClick={() => go("analytics")}>
              <ChartColumn />
              <div>
                <b>Validate retrieval overhead</b>
                <p>
                  RAG added{" "}
                  {fmt(get("latency_difference", "baseline to rag"), "ms")} with
                  unchanged accuracy in matched mock runs.
                </p>
              </div>
              <ChevronRight />
            </button>
          </Panel>
          <Assistant {...p} compact />
        </div>
      </div>
      <div className="triple">
        <Panel
          title="Evaluation scores"
          icon={ChartColumn}
          action={<a href="#analytics">Details ↗</a>}
        >
          <Bars
            rows={roles.map((r) => [
              info[r][0],
              Number(get("mean_score", r)),
              fmt(get("mean_score", r)),
              get("critical_count", r) ? "var(--red)" : undefined,
            ])}
          />
        </Panel>
        <Panel title="Operational summary" icon={Workflow}>
          <Metrics
            rows={[
              ["Tasks processed", get("volume")],
              [
                "Workflow completion",
                graphs.length
                  ? pct(get("completed", "enterprise workflows"))
                  : "Standalone",
              ],
              ["Mean latency", fmt(get("mean_latency"), "ms")],
              [
                "Eligible for deployment",
                roles.filter((r) => get("eligible", r)).length + " of 6",
              ],
              ["Open incidents", get("open_incidents", "enterprise")],
            ]}
          />
        </Panel>
        <Panel
          title="Modeled economics"
          icon={Wallet}
          action={<a href="#finance">Model ↗</a>}
        >
          <Metrics
            rows={[
              ["Variable cost", usd(get("operating_cost"))],
              ["Cost per productive task", usd(get("cost_per_productive"))],
              ...["conservative", "base", "aggressive"].map(
                (r) => [r + " ROI", pct(get("roi", r))] as [string, string],
              ),
            ]}
          />
          <small>ROI uses separate 36-month forecasts.</small>
        </Panel>
      </div>
    </>
  );
}
function App() {
  const [data, load] = useState<Data>(),
    [error, fail] = useState(false),
    [route, setRoute] = useState(location.hash),
    [scope, select] = useState("stress"),
    [small, collapse] = useState(false),
    [light, theme] = useState(localStorage.theme === "light"),
    [menu, show] = useState(false),
    [filter, setFilter] = useState("portfolio"),
    [inputs, save] = useState<Record<string, number>>({}),
    [report, choose] = useState(""),
    [notice, notify] = useState("");
  useEffect(() => {
    api<Data>("overview")
      .then(load)
      .catch(() => fail(true));
    const navigate = () => {
      setRoute(location.hash);
      show(false);
      choose("");
      setFilter("portfolio");
      if (matchMedia("(max-width: 980px)").matches) collapse(false);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);
  const [path, role] = route.slice(1).split("/"),
    i = Math.max(paths.indexOf(path), 0),
    detail = i === 1 && roles.includes(role);
  if (!data)
    return (
      <div className="loading" role="status">
        {error ? (
          <button onClick={() => location.reload()}>
            Snapshot unavailable · Retry
          </button>
        ) : (
          "Loading approved snapshot…"
        )}
      </div>
    );
  const groups = data.samples[scope].groups,
    rows = data.catalog.rows;
  const cells = [
    ...rows[scope],
    ...rows.governance,
    ...rows.forecast,
    ...rows["baseline+rag"],
  ];
  const props: Props = {
    data,
    scope,
    groups,
    get: (m, s = "portfolio") =>
      cells.find((c) => c.subject === s && c.metric === m)?.value ?? null,
    filter,
    setFilter,
  };
  const selected =
    report ||
    (detail
      ? "agent"
      : [
          "briefing",
          "performance",
          "workflows",
          "performance",
          "finance",
          "governance",
          "health",
          "briefing",
        ][i]);
  async function download(format: string) {
    const comp = selected === "comparison";
    const res = await fetch("/api/v1/exports", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        format,
        report: selected,
        cohort: comp ? "baseline" : scope,
        against: comp ? "rag" : null,
        agent:
          selected === "agent"
            ? role
            : selected === "performance" && filter !== "portfolio"
              ? filter
              : null,
        inputs: selected === "finance" ? inputs : null,
      }),
    });
    if (!res.ok) throw Error();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await res.blob());
    link.download = selected + "." + format;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
    show(false);
  }
  const titles = [
    "Enterprise AI oversight and decision intelligence",
    "Explore capabilities, evaluation results and deployment controls.",
    "Recorded LangGraph execution paths and human oversight.",
    "Compare independent outcomes across synthetic tasks.",
    "Separate benchmark costs from hypothetical economic returns.",
    "Review restrictions and unresolved controls across the registry.",
    "Historical observability and current API readiness.",
    "Ask questions about the approved synthetic evidence.",
  ];
  return (
    <div
      className={"app " + (small ? "collapsed " : "") + (light ? "light" : "")}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          show(false);
          collapse(false);
        }
      }}
    >
      <aside>
        <a href="#home" className="logo" aria-label="Nexus home">
          <svg width="37" height="40" viewBox="0 0 40 42">
            <path
              d="M20 2 37 12V30L20 40 3 30V12Z"
              stroke="currentColor"
              fill="none"
              strokeWidth="2.4"
            />
            <path
              d="M10 29V13L30 29V13M10 13L20 7L30 13M10 29L20 35L30 29"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.4"
            />
          </svg>
          <div>
            NEXUS<small>Enterprise AI</small>
          </div>
        </a>
        <nav aria-label="Command Center">
          {pages.map((name, n) => {
            const I = icons[n];
            return (
              <div key={name}>
                {[0, 3, 7].includes(n) && (
                  <small>
                    {n === 0
                      ? "Overview"
                      : n === 3
                        ? "Intelligence"
                        : "Assistant"}
                  </small>
                )}
                <a
                  href={"#" + paths[n]}
                  onClick={() => {
                    if (matchMedia("(max-width:980px)").matches)
                      collapse(false);
                  }}
                  aria-current={n === i ? "page" : undefined}
                  title={name}
                >
                  <I />
                  <span>{name}</span>
                  {n === 5 && <em>1</em>}
                </a>
              </div>
            );
          })}
        </nav>
        <div className="foot">
          <LockKeyhole />
          <span>
            Read-only access<small>Executive viewer</small>
          </span>
        </div>
      </aside>
      {small && (
        <button
          className="shade"
          aria-label="Close menu"
          onClick={() => collapse(false)}
        />
      )}
      <main>
        <header>
          <button
            aria-label="Toggle navigation"
            onClick={() => collapse(!small)}
          >
            <PanelLeft />
          </button>
          <b>Enterprise AI</b>
          <ChevronRight />
          <span>{pages[i]}</span>
          <div className="spacer" />
          <small className="stamp">
            <Clock3 />
            Historical · {data.telemetry.as_of.slice(0, 10)}
          </small>
          <span className="demo">
            <FlaskConical /> Synthetic demo
          </span>
          <button
            aria-label="Switch theme" aria-pressed={light}
            onClick={() => {
              localStorage.theme = light ? "dark" : "light";
              theme(!light);
            }}
          >
            {light ? <Moon /> : <Sun />}
          </button>
          <button
            className="bell"
            aria-label="Governance alerts"
            onClick={() => go("governance")}
          >
            <Bell />
          </button>
          <div className="avatar">EV</div>
        </header>
        <article>
          <div className="heading">
            <div>
              <h1>{detail ? info[role][0] + " Agent" : pages[i]}</h1>
              <p>{detail ? info[role][3] : titles[i]}</p>
            </div>
            <div className="tools">
              <label className="scope">
                <Layers />
                <select
                  aria-label="Benchmark"
                  value={scope}
                  onChange={(e) => {
                    select(e.target.value);
                    show(false);
                  }}
                >
                  {Object.entries(configs).map(([key, v]) => (
                    <option key={key} value={key}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              <button
                className="primary"
                onClick={() => {
                  show(!menu);
                  notify("");
                }}
              >
                <Download />
                Export
              </button>
              {menu && (
                <div className="popup panel">
                  <b>Export report</b>
                  <select
                    aria-label="Report"
                    value={selected}
                    onChange={(e) => choose(e.target.value)}
                  >
                    {[
                      "briefing",
                      ...(detail ? ["agent"] : []),
                      "performance",
                      "workflows",
                      "finance",
                      "governance",
                      "risk",
                      "comparison",
                      "health",
                    ].map((v) => (
                      <option key={v} value={v}>
                        {v === "comparison" ? "Baseline vs RAG" : v}
                      </option>
                    ))}
                  </select>
                  <div className="between">
                    {["md", "csv", "json"].map((v) => (
                      <button
                        key={v}
                        onClick={() =>
                          download(v).catch(() => notify("Export unavailable"))
                        }
                      >
                        {v === "md" ? "Markdown" : v.toUpperCase()}
                      </button>
                    ))}
                  </div>
                  <span role="status">{notice}</span>
                </div>
              )}
            </div>
          </div>
          <div className="stack enter" key={path + scope}>
            {
              [
                <Home {...props} />,
                <Agents {...props} role={detail ? role : ""} />,
                <Workflows {...props} />,
                <Analytics {...props} />,
                <Finance {...props} inputs={inputs} save={save} />,
                <Governance {...props} />,
                <Health {...props} />,
                <Assistant {...props} />,
              ][i]
            }
          </div>
          <footer>
            <Database /> Frozen synthetic data ·{" "}
            {data.telemetry.as_of.slice(0, 10)} · Simulated inference{" "}
            <ScanLine /> OPS-1
          </footer>
        </article>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
