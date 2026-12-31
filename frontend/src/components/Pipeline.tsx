const STEPS = [
  ["fetch", "Get the code"],
  ["filter", "Skip excluded files"],
  ["parse", "Parse functions, classes, routes and models"],
  ["graph", "Link imports, calls, references and inheritance"],
  ["embed", "Split into chunks and embed"],
  ["store", "Save to the database"],
];

/** These really do happen in this order, so the list is numbered. */
export default function Pipeline({ stage, failed, error }: { stage?: string; failed?: boolean; error?: string }) {
  const at = STEPS.findIndex(([key]) => key === stage);
  return (
    <div className="panel">
      <h2>{failed ? "Indexing stopped" : "Reading your repository"}</h2>
      <ol className="pipeline">
        {STEPS.map(([key, label], i) => (
          <li key={key} className={i < at ? "done" : i === at ? (failed ? "failed" : "active") : ""}>{label}</li>
        ))}
      </ol>
      {error && <p className="error">{error}</p>}
    </div>
  );
}
