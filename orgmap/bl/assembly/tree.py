"""Tier: BL · Publish the orchestrator's decisions and flag conflicts without inferring new links."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.bl.assembly import constants as c
from orgmap.bl.assembly.plan import ChartEvidence, InvalidChart, acyclic
from orgmap.bl.assembly.reconcile import reconcile
from orgmap.shared.models.results import AssemblyInput, Card, Change, Flag, Node, Snapshot, Tree
from orgmap.shared.models.scope import RunScope


class Policy(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_ASSEMBLY_", frozen=True, extra="ignore")
    max_reports: int = Field(default=c.MAX_REPORTS, gt=0)
    max_depth: int = Field(default=c.MAX_DEPTH, gt=0)


def classify(cards: dict[str, Card], inputs: AssemblyInput) -> Tree:
    tree = Tree()
    for p, card in cards.items():
        node = Node(id=p, fields={q: v.value for q, v in card.facts.items()})
        node.parentId = node.fields.get("manager")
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


def apply_plan(
    scope: RunScope, inputs: AssemblyInput, cards: dict[str, Card], flags: list[Flag]
) -> None:
    evidence = ChartEvidence(scope, inputs)
    placements = evidence.published(inputs)
    parents: dict[str, str | None] = {}
    for person, card in cards.items():
        current = card.facts.get("manager")
        if current and current.source == "human":
            if current.value not in cards:
                raise InvalidChart("A corrected manager no longer exists")
            parents[person] = current.value
            continue
        choice = placements[person]
        parents[person] = choice.manager_id
        if choice.verdict_id is None:
            if card.facts.pop("manager", None) is not None:
                flags.append(
                    Flag(person_id=person, question="manager", reason="manager_unconfirmed")
                )
            continue
        manager, verdict = evidence.options[person][choice.verdict_id]
        # A selected 'reports' verdict states the same edge in the other direction.
        card.facts["manager"] = verdict.model_copy(
            update={
                "person_id": person,
                "question": "manager",
                "value": manager,
                "reasoning": verdict.reasoning + "\n" + choice.explanation,
            }
        )
        card.unresolved = [key for key in card.unresolved if key != "manager"]
    acyclic(parents)
    for person, card in cards.items():
        report = card.facts.get("reports")
        if report and parents.get(report.value) != person:
            del card.facts["reports"]
            flags.append(Flag(person_id=person, question="reports", reason="report_unconfirmed"))


def check(tree: Tree, flags: list[Flag], policy: Policy) -> None:
    hierarchy = {
        node.id: node
        for group in (
            tree.nodes,
            tree.above,
            tree.external,
            tree.service,
            *tree.other_units.values(),
        )
        for node in group
    }
    members = {node.id for node in tree.nodes}
    above = {node.id for node in tree.above}
    counts = dict.fromkeys(hierarchy, 0)
    for person, node in hierarchy.items():

        def flag(reason: str, p: str = person, manager: str | None = node.parentId) -> None:
            flags.append(Flag(person_id=p, question="manager", reason=reason, detail=manager))

        if node.parentId is None:
            if person in members:
                flag("unplaced")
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
    apply_plan(scope, inputs, cards, flags)
    tree = classify(cards, inputs)
    for card in cards.values():
        for question in card.unresolved:
            flags.append(Flag(person_id=card.person_id, question=question, reason="unresolved"))
    check(tree, flags, policy)
    # Contact discovery can span many more accounts than the final research population.
    inputs.accounts = {a: p for a, p in inputs.accounts.items() if p in cards}
    inputs.partial_people.intersection_update(cards)
    inputs.shadows.intersection_update(cards)
    return Snapshot(
        inputs=inputs, tree=tree, cards=cards, flags=flags, method_params=policy.model_dump()
    )
