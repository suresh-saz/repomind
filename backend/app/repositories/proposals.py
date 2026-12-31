from sqlalchemy import update

from ..models import Proposal, Session


def create(**fields) -> Proposal:
    with Session() as db:
        proposal = Proposal(**fields)
        db.add(proposal)
        db.commit()
        return proposal


def get(proposal_id: int):
    with Session() as db:
        return db.get(Proposal, proposal_id)


def claim(proposal_id: int) -> bool:
    """Atomically move pending -> running, so a patch can only be approved once."""
    with Session() as db:
        changed = db.execute(update(Proposal).where(Proposal.id == proposal_id, Proposal.status == "pending")
                             .values(status="running")).rowcount
        db.commit()
        return bool(changed)


def finish(proposal_id: int, result: dict):
    with Session() as db:
        proposal = db.get(Proposal, proposal_id)
        proposal.status, proposal.result = result["status"], result
        db.commit()
