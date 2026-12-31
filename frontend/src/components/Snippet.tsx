import CodeView from "./CodeView";

type Props = { id?: string; name: string; path: string; start: number; note?: string; source: string; open?: boolean; onToggle?: (open: boolean) => void };

export default function Snippet({ id, name, path, start, note, source, open, onToggle }: Props) {
  return (
    <details className="snippet" id={id} open={open} onToggle={(e) => onToggle?.(e.currentTarget.open)}>
      <summary>
        <strong>{name}</strong>
        <span className="muted">{path}, line {start}</span>
        {note && <span className="muted">{note}</span>}
      </summary>
      <CodeView source={source} start={start} />
    </details>
  );
}
