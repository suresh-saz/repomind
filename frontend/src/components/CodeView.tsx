const TOKEN = /(#.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\b(def|class|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|try|except|finally|raise|pass|break|continue|lambda|yield|async|await|None|True|False|self)\b|(@[\w.]+)|\b(\d+(?:\.\d+)?)\b/g;
const KIND = ["comment", "string", "keyword", "decorator", "number"];

/** Tiny Python highlighter. Builds React elements, so repository text is never treated as HTML. */
function colour(line: string) {
  const out: React.ReactNode[] = [];
  let last = 0;
  for (const m of line.matchAll(TOKEN)) {
    out.push(line.slice(last, m.index));
    const group = m.slice(1).findIndex(Boolean);
    out.push(<span key={m.index} className={"t-" + KIND[group]}>{m[0]}</span>);
    last = m.index! + m[0].length;
  }
  out.push(line.slice(last));
  return out;
}

export default function CodeView({ source, start = 1, mark }: { source: string; start?: number; mark?: number }) {
  return (
    <pre className="code">
      {source.split("\n").map((line, i) => (
        <div key={i} className={start + i === mark ? "line marked" : "line"}>
          <span className="num">{start + i}</span><code>{colour(line)}</code>
        </div>
      ))}
    </pre>
  );
}
