import type { Ref } from "../types";

export default function SymbolPicker({ symbols, value, onChange }: { symbols: Ref[]; value: string; onChange: (v: string) => void }) {
  const routes = symbols.filter((s) => s.route);
  const rest = symbols.filter((s) => !s.route);
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label="Choose code">
      <option value="">Choose a function, method or class</option>
      {routes.length > 0 && <optgroup label="API routes">{routes.map((s) => <option key={s.id} value={s.id}>{s.route} ({s.id})</option>)}</optgroup>}
      <optgroup label="All code">{rest.map((s) => <option key={s.id} value={s.id}>{s.id}</option>)}</optgroup>
    </select>
  );
}
