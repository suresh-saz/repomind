import type { Ref, Step } from "../types";

const W = 250, H = 66, BOX = 200;
const short = (id: string) => id.split(".").slice(-2).join(".");

/** One column per step away from the chosen symbol. Amber dashed lines are guesses. */
export default function Graph({ root, steps, selected, onSelect }:
  { root: Ref; steps: Step[]; selected: string; onSelect: (id: string) => void }) {
  const columns: Ref[][] = [[root]];
  steps.forEach((s) => (columns[s.depth] ||= []).push(s));
  const pos = new Map<string, { x: number; y: number }>();
  columns.forEach((col, x) => col.forEach((r, y) => pos.set(r.id, { x: x * W + 8, y: y * H + 8 })));
  const width = columns.length * W - (W - BOX) + 16;
  const height = Math.max(...columns.map((c) => c.length)) * H + 8;
  const tag = (r: Ref) => r.route || r.tag || (r.model ? "data model" : r.kind);

  return (
    <div className="graph">
      <svg width={width} height={height}>
        {steps.map((s) => {
          const a = pos.get(s.via) ?? pos.get(root.id)!;
          const b = pos.get(s.id)!;
          return <path key={s.id} className={"edge " + s.confidence}
            d={`M${a.x + BOX},${a.y + 24} C${a.x + BOX + 30},${a.y + 24} ${b.x - 30},${b.y + 24} ${b.x},${b.y + 24}`} />;
        })}
        {columns.flat().map((r) => {
          const p = pos.get(r.id)!;
          return (
            <g key={r.id} transform={`translate(${p.x},${p.y})`} tabIndex={0} role="button" aria-label={`Show code for ${r.id}`}
              className={["node", r.id === root.id && "root", r.id === selected && "selected"].filter(Boolean).join(" ")}
              onClick={() => onSelect(r.id)} onKeyDown={(e) => e.key === "Enter" && onSelect(r.id)}>
              <title>{r.id}</title>
              <rect width={BOX} height="48" rx="6" />
              <text x="12" y="20" className="name">{short(r.id).length > 25 ? short(r.id).slice(0, 24) + "…" : short(r.id)}</text>
              <text x="12" y="37" className="kind">{tag(r).slice(0, 30)}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
