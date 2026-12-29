import type { Workflow, WorkflowKey } from "../lib/api";
import { words } from "../lib/format";

/** Hand-placed columns and rows: a stable drawing is easier to learn than an automatic one. */
const LAYOUT: Record<WorkflowKey, Record<string, [number, number]>> = {
  refund: {
    none: [0, 1], created: [1, 1], validated: [2, 1], executing: [4, 1], completed: [5, 1],
    pending: [2.5, 2], approved: [3.6, 2], failed: [5, 2], rejected: [2, 3], expired: [3.4, 3],
  },
  access: {
    none: [0, 1], submitted: [1, 1], pending: [2, 1], approved: [3, 1], active: [4, 1],
    revoked: [5, 1], rejected: [2, 2.3], expired: [3, 2.3],
  },
  operations: {
    none: [0, 1], requested: [1, 1], authorized: [2, 1], isolated: [3, 1], in_progress: [4, 1],
    work_done: [5, 1], inspected: [5, 2.3], closed: [4, 2.3], rejected: [1, 2.3], expired: [2, 2.3],
    aborted: [3, 2.3],
  },
};
const W = 112;
const H = 34;
const STEP_X = 158;
const STEP_Y = 82;

const at = ([x, y]: [number, number]) => ({ x: x * STEP_X + W / 2 + 8, y: (y - 1) * STEP_Y + 46 });

/** The point where the line from the centre towards (dx, dy) leaves the box. */
function border(cx: number, cy: number, dx: number, dy: number) {
  const scale = Math.min(
    dx === 0 ? Infinity : W / 2 / Math.abs(dx),
    dy === 0 ? Infinity : H / 2 / Math.abs(dy),
  );
  return { x: cx + dx * scale, y: cy + dy * scale };
}

export interface MachineProps {
  workflow: Workflow;
  current?: string;
  visited?: [string, string][];
  /** Edges that somebody can take now. */
  enabled?: [string, string][];
  /** An edge that is not part of the lifecycle, taken by a faulty model. */
  highlight?: { edge: [string, string]; bad: boolean };
}

export function StateMachine({ workflow, current, visited = [], enabled, highlight }: MachineProps) {
  const layout = LAYOUT[workflow.key];
  const has = (list: [string, string][], [a, b]: [string, string]) =>
    list.some(([x, y]) => x === a && y === b);
  const drawn = [...workflow.edges];
  if (highlight && highlight.edge[0] !== highlight.edge[1] && !has(drawn, highlight.edge))
    drawn.push(highlight.edge);
  const rows = Math.max(...Object.values(layout).map((p) => p[1]));
  return (
    <div className="overflow-x-auto p-3">
      <svg
        viewBox={`0 0 ${5 * STEP_X + W + 16} ${(rows - 1) * STEP_Y + 78}`}
        className="mx-auto w-full max-w-4xl min-w-[640px]"
        role="img"
        aria-label={`State diagram of ${workflow.title}.${current ? ` Current state: ${words(current)}.` : ""}`}
      >
        <defs>
          {[
            ["idle", "#4a5878"],
            ["seen", "#a78bfa"],
            ["open", "#22d3ee"],
            ["bad", "#fb7185"],
          ].map(([id, color]) => (
            <marker key={id} id={`tip-${id}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0 0.8 7 4 0 7.2z" fill={color} />
            </marker>
          ))}
        </defs>
        {drawn.map((edge) => {
          const [from, to] = edge;
          const a = at(layout[from] ?? [0, 0]);
          const b = at(layout[to] ?? [0, 0]);
          const twoWay = has(drawn, [to, from]);
          // Flat edges that would run through another box are bent around it.
          const crosses = a.y === b.y && Math.abs(b.x - a.x) > STEP_X * 1.4;
          const mx = (a.x + b.x) / 2;
          const my = (a.y + b.y) / 2 + (crosses ? -56 : twoWay ? (a.x < b.x ? -20 : 20) : 0);
          const p = border(a.x, a.y, mx - a.x, my - a.y);
          const q = border(b.x, b.y, mx - b.x, my - b.y);
          const isMarked = highlight && highlight.edge[0] === from && highlight.edge[1] === to;
          const kind = isMarked
            ? highlight.bad ? "bad" : "seen"
            : enabled && has(enabled, edge) ? "open"
            : enabled && from === current ? "bad"
            : has(visited, edge) ? "seen" : "idle";
          const color = { idle: "#4a5878", seen: "#a78bfa", open: "#22d3ee", bad: "#fb7185" }[kind];
          return (
            <path
              key={`${from}-${to}`}
              d={`M${p.x} ${p.y} Q${mx} ${my} ${q.x} ${q.y}`}
              fill="none"
              stroke={color}
              strokeWidth={kind === "idle" ? 1.4 : 2.4}
              strokeDasharray={kind === "bad" ? "5 4" : undefined}
              markerEnd={`url(#tip-${kind})`}
            >
              <title>{`${words(from)} to ${words(to)}`}</title>
            </path>
          );
        })}
        {workflow.statuses.map((status) => {
          const { x, y } = at(layout[status] ?? [0, 0]);
          const isCurrent = status === current;
          const terminal = workflow.terminal.includes(status);
          return (
            <g key={status}>
              <rect
                x={x - W / 2} y={y - H / 2} width={W} height={H} rx={terminal ? H / 2 : 6}
                fill={isCurrent ? "#6d3ff0" : "#182036"}
                stroke={isCurrent ? "#c4b5fd" : "#3a4768"} strokeWidth={isCurrent ? 2 : 1.2}
              />
              {terminal && (
                <rect
                  x={x - W / 2 + 3.5} y={y - H / 2 + 3.5} width={W - 7} height={H - 7} rx={H / 2 - 3.5}
                  fill="none" stroke={isCurrent ? "#c4b5fd" : "#3a4768"} strokeWidth={0.9}
                />
              )}
              <text x={x} y={y + 4.5} textAnchor="middle" fontSize={13} fontWeight={isCurrent ? 600 : 400} fill={isCurrent ? "#fff" : "#d5dbea"}>
                {status === "none" ? "not created" : words(status)}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function MachineLegend({ live }: { live?: boolean }) {
  const items = live
    ? [["#22d3ee", "possible now", ""], ["#fb7185", "blocked now", "5 4"], ["#a78bfa", "already taken", ""]]
    : [["#a78bfa", "taken", ""], ["#fb7185", "violating step", "5 4"]];
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 border-t border-line px-4 py-2 text-sm text-dim">
      {items.map(([color, label, dash]) => (
        <li key={label} className="flex items-center gap-2">
          <svg width="26" height="6" aria-hidden>
            <path d="M0 3h26" stroke={color} strokeWidth="2.4" strokeDasharray={dash} />
          </svg>
          {label}
        </li>
      ))}
      <li>Double outline: terminal state</li>
    </ul>
  );
}
