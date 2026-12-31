from sqlalchemy import delete

from ..models import ChunkRow, RelationRow, Session, SymbolRow


def save(repo_id, symbols, relations, chunks):
    with Session() as db:
        for table in (SymbolRow, RelationRow, ChunkRow):
            db.execute(delete(table).where(table.repo_id == repo_id))
        db.add_all(SymbolRow(repo_id=repo_id, name=s.id, kind="model" if s.is_model else s.kind,
                             path=s.path, start=s.start, end=s.end, route=s.route)
                   for s in symbols)
        db.add_all(RelationRow(repo_id=repo_id, type=t, source=a, target=b, line=n, confidence=c)
                   for t, a, b, n, c in relations)
        db.add_all(ChunkRow(repo_id=repo_id, symbol=sid, text=text) for sid, text in chunks)
        db.commit()
