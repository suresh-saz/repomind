def make_chunks(symbols):
    """One chunk per function; long ones are split with overlap. Classes with methods are skipped."""
    owners = {s.cls for s in symbols.values()}
    chunks = []  # (symbol id, text)
    for sid, s in symbols.items():
        if sid in owners:
            continue
        lines = s.source.splitlines()
        for start in range(0, max(len(lines) - 10, 1), 50):
            body = "\n".join(lines[start:start + 60])
            chunks.append((sid, f"{sid} {s.route} {s.doc}\n{body}"))
    return chunks
