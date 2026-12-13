"""Tier: BL · Stage 7 keeps evidence-backed agent decisions distinct from source hypotheses."""

import json
from uuid import uuid4

from orgmap.dal.interfaces.research import ResearchSession
from orgmap.shared.models.research import Merge, Resolution, Result, Split

from .evidence import ResearchError, align, require_person


def decide(
    tx: ResearchSession, actor: str, request: Merge | Split | Resolution, threshold: float
) -> Result:
    evidence = align(tx, request.evidence, threshold)
    if isinstance(request, Resolution):
        subject, decision, target = resolve(tx, actor, request)
    elif isinstance(request, Merge):
        subject, decision, target = merge(tx, request)
    else:
        subject, decision, target = split(tx, request)
    tx.write(
        "record",
        subject=subject,
        decision=decision,
        target=target,
        evidence=json.dumps(evidence),
        reasoning=request.reasoning,
        actor=actor,
    )
    return Result(details=dict(subject=subject, decision=decision, target=target))


def resolve(tx: ResearchSession, actor: str, request: Resolution) -> tuple[str, str, str]:
    cluster, decision, target = request.cluster, request.decision, request.target
    rows = tx.rows("resolution", actor=actor, cluster=cluster)
    if not rows:
        raise ResearchError("Claim the mention item before resolving this cluster")
    if decision == "new_shadow_person":
        target = f"shadow:{uuid4()}"
        tx.write("shadow", person=target, name=request.target)
        tx.write("link", cluster=cluster, person=target)
    elif decision == "link_to_account":
        account = tx.rows("account", account=target)
        if not account:
            raise ResearchError("Expected an existing account")
        target = account[0]["person_id"]
        tx.write("link", cluster=cluster, person=target)
    elif decision == "merge_with_cluster":
        if target == cluster or not target or not tx.rows("groups", cluster=target):
            raise ResearchError("Expected another cluster")
        ids = [r["mention_id"] for r in tx.rows("groups", cluster=cluster)]
        tx.write("group_move", target=target, cluster=cluster, ids=ids)
    else:
        ids_set = {r["mention_id"] for r in tx.rows("groups", cluster=cluster)}
        if not request.mention_ids or not set(request.mention_ids) < ids_set:
            raise ResearchError("Choose a nonempty proper subset of mention IDs")
        target = f"split:{uuid4()}"
        tx.write("group_move", target=target, cluster=cluster, ids=request.mention_ids)
        tx.write("split_queue", cluster=target)
    state = "open" if decision == "split" else "closed"
    tx.write("finish", state=state, detail=decision, item=rows[0]["item_id"])
    return cluster, decision, str(target)


def merge(tx: ResearchSession, request: Merge) -> tuple[str, str, str]:
    if request.a == request.b:
        raise ResearchError("Choose two distinct people")
    require_person(tx, request.a)
    require_person(tx, request.b)
    for operation in ("reassign", "relink", "merge"):
        tx.write(operation, person=request.b, target=request.a)
    tx.write("reset_identity", person=request.b)
    tx.write("shadow_queue", person=request.a)
    return request.b, "merge", request.a


def split(tx: ResearchSession, request: Split) -> tuple[str, str, str]:
    rows = tx.rows("account", account=request.account_id)
    if (
        not rows
        or rows[0]["person_id"] != request.person_id
        or request.account_id == request.person_id
    ):
        raise ResearchError("Choose a merged secondary account")
    tx.write("split", account=request.account_id)
    tx.write("reinstate", person=request.account_id)
    tx.write("shadow_queue", person=request.account_id)
    return request.person_id, "split", request.account_id
