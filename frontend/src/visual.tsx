import { hierarchy, tree } from "d3-hierarchy";
import { line, curveMonotoneX, area } from "d3-shape";
import { useId, useState, type ReactNode } from "react";
import {
  ArrowUpRight,
  Check,
  AlertTriangle,
  Network,
  Layers3,
  Maximize2,
  Minimize2,
  type LucideIcon,
} from "lucide-react";
import { info, roles, pct, fmt, go, type Props } from "./data";
export function Panel({
  title,
  icon: Icon,
  action,
  children,
  cls = "",
}: {
  title: string;
  icon: LucideIcon;
  action?: ReactNode;
  children: ReactNode;
  cls?: string;
}) {
  return (
    <section className={"panel " + cls}>
      <div className="panel-head">
        <Icon size={18} />
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Tag({
  children,
  bad = false,
  neutral = false,
}: {
  children: ReactNode;
  bad?: boolean;
  neutral?: boolean;
}) {
  return (
    <span className={"tag " + (bad ? "bad" : neutral ? "neutral" : "good")}>
      {children}
    </span>
  );
}
export function IconBox({ role }: { role: string }) {
  const [, I, color] = info[role];
  return (
    <span className="iconbox" style={{ color }}>
      <I size={21} />
    </span>
  );
}
export function Bars({ rows }: { rows: [string, number, string, string?][] }) {
  return (
    <div className="bars">
      {rows.map(([name, width, label, color]) => (
        <div key={name} title={name + " · " + label}>
          <span>{name}</span>
          <div className="track">
            <div
              style={{
                width: Math.max(0, Math.min(100, width)) + "%",
                background: color,
              }}
            />
          </div>
          <b>{label}</b>
        </div>
      ))}
    </div>
  );
}
export function Chart({
  values,
  labels,
  unit = "",
  color = "var(--cyan)",
}: {
  values: number[];
  labels: string[];
  unit?: string;
  color?: string;
}) {
  const id = useId(),
    [i, set] = useState(values.length - 1),
    j = Math.min(i, values.length - 1);
  const min = Math.min(0, ...values),
    max = Math.max(0, ...values),
    y = (v: number) => 151 - (139 * (v - min)) / (max - min || 1),
    x = (n: number) => 8 + (n * 484) / (values.length - 1);
  const path = line<number>()
    .x((_, n) => x(n))
    .y(y)
    .curve(curveMonotoneX);
  const shade = area<number>()
    .x((_, n) => x(n))
    .y0(y(0))
    .y1(y)
    .curve(curveMonotoneX);
  return (
    <div className="plot">
      <div className="between">
        <small>{labels[j]}</small>
        <strong>{fmt(values[j], unit)}</strong>
      </div>
      <svg
        viewBox="0 0 500 164"
        role="img"
        aria-label={
          "Range " +
          fmt(Math.min(...values), unit) +
          " to " +
          fmt(Math.max(...values), unit)
        }
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          set(
            Math.round(((e.clientX - r.left) / r.width) * (values.length - 1)),
          );
        }}
      >
        <defs>
          <linearGradient id={id} x2="0" y2="1">
            <stop stopColor={color} stopOpacity=".32" />
            <stop offset="1" stopColor={color} stopOpacity=".02" />
          </linearGradient>
        </defs>
        {[12, 47, 82, 117, 151].map((n) => (
          <path
            key={n}
            d={"M8 " + n + "H492"}
            stroke="var(--line)"
            strokeDasharray="3 4"
          />
        ))}
        <path d={"M8 " + y(0) + "H492"} stroke="var(--muted)" />
        <path d={shade(values)!} fill={"url(#" + id + ")"} />
        <path d={path(values)!} fill="none" stroke={color} strokeWidth="2.7" />
        <circle cx={x(j)} cy={y(values[j])} r="5" fill={color} />
      </svg>
      <input
        aria-label="Inspect chart point"
        type="range"
        min={0}
        max={values.length - 1}
        value={j}
        onChange={(e) => set(+e.target.value)}
      />
      <div className="between">
        <small>{labels[0]}</small>
        <small>{labels.at(-1)}</small>
      </div>
    </div>
  );
}
function Core() {
  return (
    <div className="core">
      <svg viewBox="-120 -120 240 240" aria-hidden="true">
        {[114, 100, 94, 78, 72].map((r, i) => (
          <circle
            key={r}
            r={r}
            fill="none"
            stroke="currentColor"
            opacity={[0.28, 0.7, 0.4, 0.96, 0.6][i]}
            strokeWidth={[1, 5, 1, 3, 1][i]}
            strokeDasharray={["1 6", "2 6", "", "74 7 13 7", ""][i]}
          />
        ))}
        {Array.from({ length: 24 }, (_, i) => (
          <ellipse
            key={i}
            rx={88}
            ry={63}
            transform={"rotate(" + i * 7.5 + ")"}
            fill="none"
            stroke="currentColor"
            opacity=".24"
          />
        ))}
        <circle r="66" fill="#082238" stroke="#3aeaff" />
      </svg>
      <div>
        <Layers3 size={28} />
        <b>AI Operations</b>
        <small>CORE</small>
      </div>
    </div>
  );
}
export function Orbit({ get, groups }: Props) {
  const [active, set] = useState(""),
    [zoom, expand] = useState(false);
  const layout = tree<string>()
    .size([Math.PI * 2, 1])(
      hierarchy("core", (d) => (d === "core" ? roles : [])),
    )
    .leaves();
  const points = layout.map((n) => ({
    role: n.data,
    x: 50 + 37 * Math.sin(n.x),
    y: 50 - 36 * Math.cos(n.x),
  }));
  return (
    <Panel
      title="AI Operations Network"
      icon={Network}
      cls={"orbit " + (zoom ? "zoom" : "")}
      action={
        <>
          <small className="portfolio">Portfolio view</small>
          <button
            aria-expanded={zoom}
            aria-label={zoom ? "Restore network" : "Expand network"}
            onClick={() => expand(!zoom)}
          >
            {zoom ? <Minimize2 /> : <Maximize2 />}
          </button>
        </>
      }
    >
      <div
        className="field"
        onKeyDown={(e) => {
          if (e.key === "Escape") expand(false);
        }}
      >
        <svg
          className="links"
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {[20, 29, 40, 47].map((r) => (
            <ellipse
              key={r}
              cx="50"
              cy="50"
              rx={r}
              ry={r}
              stroke="var(--cyan)"
              fill="none"
              strokeOpacity=".19"
              strokeDasharray={r === 40 ? "" : "3 6"}
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {points.map(({ x, y, role }) => (
            <g
              key={role}
              stroke={
                get("critical_count", role) ? "var(--red)" : "var(--cyan)"
              }
              opacity={active === role ? 1 : 0.62}
            >
              <line
                x1="50"
                y1="50"
                x2={x}
                y2={y}
                strokeWidth={active === role ? 3 : 1.4}
                vectorEffect="non-scaling-stroke"
              />
              <circle
                cx={50 + (x - 50) * 0.57}
                cy={50 + (y - 50) * 0.57}
                r=".48"
                fill="currentColor"
              />
            </g>
          ))}
        </svg>
        <Core />
        {points.map(({ x, y, role }) => {
          const g = groups[role],
            fail = g.pass_rate < 1;
          return (
            <button
              key={role}
              style={{ left: x + "%", top: y + "%" }}
              className={"node " + (fail ? "failed" : "")}
              onFocus={() => set(role)}
              onBlur={() => set("")}
              onMouseEnter={() => set(role)}
              onMouseLeave={() => set("")}
              onClick={() => go("agents/" + role)}
            >
              <IconBox role={role} />
              <span>
                <b>{info[role][0]}</b>
                <small>
                  <i />
                  {fail ? "Critical" : "Passing"} <em>·</em>{" "}
                  {String(get("lifecycle", role))}
                </small>
              </span>
              {active === role && (
                <span className="tip">
                  {pct(g.pass_rate)} pass · {fmt(get("volume", role))} tasks ·{" "}
                  {get("eligible", role) ? "Eligible" : "Restricted"}{" "}
                  <ArrowUpRight size={13} />
                </span>
              )}
            </button>
          );
        })}
      </div>
      <div className="legend">
        <span>
          <Check /> Passing
        </span>
        <span>
          <AlertTriangle /> Critical finding
        </span>
        <span>Portfolio links · No task flow</span>
      </div>
    </Panel>
  );
}
