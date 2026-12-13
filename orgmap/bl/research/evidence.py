"""Tier: BL · Stage 7 rejects the whole decision if even one citation cannot be aligned."""

from orgmap.bl.verification.service import align_quote
from orgmap.dal.interfaces.research import ResearchSession
from orgmap.shared.models.research import Data, Quote
from orgmap.shared.models.verification import SourceSegment


class ResearchError(ValueError):
    """Only controlled messages from this exception may reach the model."""


def align(tx: ResearchSession, evidence: list[Quote], threshold: float) -> list[Data]:
    accepted = []
    failed = []
    for index, citation in enumerate(evidence):
        segments = [
            SourceSegment.model_validate(row) for row in tx.rows("segments", msg=citation.msg_id)
        ]
        aligned = (
            align_quote(segments, citation.msg_id, citation.quote, threshold) if segments else None
        )
        if aligned is None:
            failed.append(f"{index + 1} ({citation.msg_id})")
        else:
            accepted.append(aligned.model_dump(mode="json"))
    if failed:
        raise ResearchError("quote_not_found for citations " + ", ".join(failed))
    return accepted


def require_person(tx: ResearchSession, person: str) -> None:
    if not tx.rows("person", person=person):
        raise ResearchError("Unknown or merged person ID")


def held(tx: ResearchSession, actor: str, item: str) -> Data:
    rows = tx.rows("held", actor=actor, item=item)
    if not rows:
        raise ResearchError("Claim this item first or renew its expired lease")
    return rows[0]
