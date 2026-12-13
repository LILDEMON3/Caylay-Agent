"""Tier: BL · Optimize only proposed edges and record every displaced verdict for review."""

from typing import Self

from pydantic import Field, FiniteFloat, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.bl.assembly import constants as c
from orgmap.bl.assembly.reconcile import reconcile
from orgmap.bl.graph.service import edmonds_tree
from orgmap.shared.models.graph import ManagerEdge
from orgmap.shared.models.results import AssemblyInput, Card, Change, Flag, Node, Snapshot, Tree
from orgmap.shared.models.scope import RunScope


class Policy(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_ASSEMBLY_", frozen=True)
    low: FiniteFloat = Field(default=c.LOW, gt=0)
    medium: FiniteFloat = c.MEDIUM
    high: FiniteFloat = c.HIGH
    root_weight: FiniteFloat = c.ROOT_WEIGHT
    max_reports: int = Field(default=c.MAX_REPORTS, gt=0)
    max_depth: int = Field(default=c.MAX_DEPTH, gt=0)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if not self.low < self.medium < self.high:
            raise ValueError("Confidence weights must increase strictly")
        return self


def classify(cards: dict[str, Card], inputs: AssemblyInput) -> Tree:
    tree = Tree()
    for p, card in cards.items():
        node = Node(id=p, fields={q: v.value for q, v in card.facts.items()})
        relation = card.facts.get("relation_to_unit")
        node.confidence = relation.confidence if relation else None
        node.partial = p in inputs.partial_people
        node.shadow = p in inputs.shadows
        kind = relation.value if relation else c.UNKNOWN
        if kind in c.MEMBERS:
            tree.nodes.append(node)
        elif kind == c.ABOVE:
            tree.above.append(node)
        elif kind == c.OTHER:
            tree.other_units.setdefault(node.fields.get("unit", c.UNKNOWN), []).append(node)
        elif kind == c.SERVICE:
            tree.service.append(node)
        else:
            tree.external.append(node)
        seed = inputs.seed_rounds.get(p) == 0
        if relation is None:
            if seed:
                tree.unresolved_seeds.append(p)
        elif seed != (kind in c.MEMBERS):
            changes = tree.removed_seeds if seed else tree.added_members
            changes.append(
                Change(person_id=p, verdict=relation, expansion_round=inputs.seed_rounds.get(p))
            )
    return tree


def candidates(cards: dict[str, Card], eligible: set[str], policy: Policy) -> list[ManagerEdge]:
    edges = []
    for p in sorted(eligible):
        decision = cards[p].facts.get("manager")
        if decision is None:
            continue
        choices = (
            {} if decision.source == "human" else dict.fromkeys(decision.alternatives, policy.low)
        )
        # One human edge outweighs every machine edge that might displace it.
        # Human-only cycles remain visible as conflicts.
        choices[decision.value] = (
            max(policy.root_weight, policy.high) + policy.high * len(eligible)
            if decision.source == "human"
            else getattr(policy, decision.confidence)
        )
        for parent, weight in sorted(choices.items()):
            if parent in eligible and parent != p:
                edges.append(ManagerEdge(manager=parent, report=p, weight=weight))
    return edges


def check(tree: Tree, flags: list[Flag], policy: Policy) -> None:
    hierarchy = {node.id: node for node in tree.nodes + tree.above}
    above = {node.id for node in tree.above}
    counts = dict.fromkeys(hierarchy, 0)
    for person, node in hierarchy.items():

        def flag(reason: str, p: str = person, manager: str | None = node.parentId) -> None:
            flags.append(Flag(person_id=p, question="manager", reason=reason, detail=manager))

        if node.parentId is None:
            flag("unplaced")
        if node.parentId != node.fields.get("manager"):
            flag("manager_displaced")
        if node.parentId is None:
            continue
        counts[node.parentId] += 1
        parent = hierarchy[node.parentId]
        if parent.id in above and person not in above:
            flag("check_unit_head")
        if parent.id not in above and person in above:
            flag("inverted_band")
        if (
            "unit" in node.fields
            and parent.fields.get("unit", node.fields["unit"]) != node.fields["unit"]
        ):
            flag("different_units")
        ancestor = node
        for _ in range(policy.max_depth + 1):
            if ancestor.parentId is None:
                break
            ancestor = hierarchy[ancestor.parentId]
        else:
            flag("deep_subtree")
    for p, count in counts.items():
        if count > policy.max_reports:
            flags.append(Flag(person_id=p, question="reports", reason="wide_subtree"))


def assemble(scope: RunScope, inputs: AssemblyInput, policy: Policy) -> Snapshot:
    flags: list[Flag] = []
    cards = reconcile(scope, inputs, flags)
    tree = classify(cards, inputs)
    eligible = {node.id for node in tree.nodes + tree.above}
    parents = (
        edmonds_tree(candidates(cards, eligible, policy), policy.root_weight, sorted(eligible))
        if eligible
        else {}
    )
    for node in tree.nodes + tree.above:
        node.parentId = parents.get(node.id)
    for group in tree.other_units.values():
        for node in group:
            node.links = [
                peer.id
                for peer in tree.nodes
                if peer.fields.get("function")
                and peer.fields["function"] == node.fields.get("function")
            ]
            if node.fields.get("manager") in eligible:
                flags.append(
                    Flag(person_id=node.id, question="manager", reason="other_unit_reports_inside")
                )
    for node in tree.service:
        node.links = [
            target for key in ("manager", "reports") if (target := node.fields.get(key)) in cards
        ]
    for card in cards.values():
        for question in card.unresolved:
            flags.append(Flag(person_id=card.person_id, question=question, reason="unresolved"))
    check(tree, flags, policy)
    return Snapshot(
        inputs=inputs, tree=tree, cards=cards, flags=flags, method_params=policy.model_dump()
    )
