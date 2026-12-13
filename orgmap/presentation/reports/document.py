"""Tier: Presentation · Stream a standalone document with exact quotes and an inline SVG."""

from collections.abc import Iterator
from datetime import UTC, timedelta
from html import escape
from itertools import batched
from pathlib import Path

from orgmap.shared.models.results import Citation, MentionGroup, Snapshot
from orgmap.shared.models.scope import RunScope

from .chart import graph
from .constants import QUESTIONS, ROW_BATCH, UNKNOWN
from .people import Person, people

STYLE = Path(__file__).with_name("report.css").read_text(encoding="utf-8")


def timestamp(source: Citation) -> str:
    if source.conversation_start is None:
        return "Timestamp unavailable"
    instant = source.conversation_start.astimezone(UTC)
    if source.start_offset_s is None:
        kind = "Conversation start (segment time unavailable)"
    else:
        instant += timedelta(seconds=source.start_offset_s)
        kind = "Segment start"
    return f"{kind} · {instant.isoformat().replace('+00:00', 'Z')}"


def citation(source: Citation) -> str:
    metadata = [
        "Conversation " + (source.conversation_id or "unavailable"),
        timestamp(source),
        "Message " + source.msg_id,
    ]
    if source.speaker_account:
        metadata.append("Speaker " + source.speaker_account)
    return (
        f'<blockquote dir="auto">{escape(source.quote)}</blockquote>'
        f"<small>{escape(' · '.join(metadata))}</small>"
    )


def evidence(row: Person, rows: dict[str, Person]) -> str:
    parts = []
    for question, label in QUESTIONS.items():
        fact = row.card.facts.get(question)
        if not fact:
            continue
        value = row.values[question]
        if question in {"manager", "reports"} and fact.value in rows:
            value = rows[fact.value].title
        quotes = "".join(citation(source) for source in fact.evidence)
        parts.append(f"""<article><b>{label} · <bdi>{escape(value)}</bdi></b>
        <small>{fact.source.capitalize()} · {fact.confidence} confidence</small>
        {quotes}<p dir="auto">{escape(fact.reasoning)}</p></article>""")
    if not parts:
        parts.append("<p>No verified quotes. No conclusion published.</p>")
    if row.parent is None and row.explanation:
        parts.append(
            f'<article><b>No confirmed manager</b><p dir="auto">{escape(row.explanation)}</p></article>'
        )
    return "".join(parts)


def table_row(row: Person, rows: dict[str, Person], organization: str) -> str:
    manager = rows[row.parent].title if row.parent in rows else "No confirmed manager"
    ids = "<br>".join(f"<bdi>{escape(a)}</bdi>" for a in row.accounts)
    if not ids:
        ids = f"<small>Person ID</small>{escape(row.identifier)}"
    function = row.values.get("function", UNKNOWN)
    unit = row.values.get("unit", "Unit unresolved")
    relation = row.values.get("relation_to_unit", UNKNOWN)
    level = row.values.get("level", "")
    return f"""<tr><td>{ids}</td><td><bdi>{escape(row.name)}</bdi></td>
    <td>{escape(function)}<small>{escape(unit)} · {escape(organization)}</small></td>
    <td>{escape(relation)}<small>{escape(level)}</small></td>
    <td>{escape(manager)}</td><td>{evidence(row, rows)}</td></tr>"""


def mention_row(group: MentionGroup, rows: dict[str, Person]) -> str:
    linked = rows.get(group.person_id) if group.person_id else None
    names = ", ".join(dict.fromkeys(ref.surface_text for ref in group.references))
    matches = []
    for account, number in sorted(group.account_rounds.items()):
        origin = (
            "Known contact"
            if number is None
            else ("Input batch" if number == 0 else f"Expansion round {number}")
        )
        matches.append(f"<small>{origin} · {escape(account)}</small>")
    if linked and not matches:
        matches.append("<small>Shadow person · no account</small>")
    title = escape(linked.title) if linked else "Unresolved"
    basis = ""
    if group.reasoning:
        support = "".join(citation(q) for q in group.evidence)
        basis = f'<article><b>Identity decision</b><p dir="auto">{escape(group.reasoning)}</p>{support}</article>'
    excerpts = "".join(
        f"<article><bdi>{escape(ref.surface_text)}</bdi>{citation(ref)}</article>"
        for ref in group.references
    )
    return f"""<tr><td><bdi>{escape(names)}</bdi><small>{escape(group.cluster_id)}</small></td>
    <td>{len(group.references)}</td><td>{title}{"".join(matches)}</td><td>{basis}{excerpts}</td></tr>"""


def mention_table(snapshot: Snapshot, rows: dict[str, Person]) -> Iterator[str]:
    groups = snapshot.inputs.mentions
    yield "<h2><span>02</span> Mentions</h2>"
    if groups is None:
        yield "<p>This revision predates the saved mention table.</p>"
        return
    if not groups:
        yield "<p>No verified mentions in this revision.</p>"
        return
    yield """<p>Counts reflect verified mention claims. Repetition alone does not establish identity.</p>
    <section><table class="mentions"><thead><tr><th>Mentioned as</th><th>Count</th>
    <th>Resolved person and accounts</th><th>Identity evidence and source quotes</th></tr></thead><tbody>"""
    for batch in batched(groups, ROW_BATCH):
        yield "".join(mention_row(group, rows) for group in batch)
    yield "</tbody></table></section>"


def report(scope: RunScope, snapshot: Snapshot) -> Iterator[str]:
    rows = people(snapshot)
    organization = snapshot.inputs.organization_name or scope.organization_id
    org = escape(organization)
    yield f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{org} · Organization report</title><style>{STYLE}</style></head>
    <body><header><b>CORNUCOPIA / {scope.env.upper()}</b>
    <h1>{org} · Organization report</h1>
    <small>Organization {escape(scope.organization_id)} · Run {scope.run_id} · Revision {snapshot.tree.snapshot_id}</small></header>"""
    if snapshot.inputs.chart is None:
        yield "<p>Historical revision. This chart predates orchestrator review. Original account IDs and source times may be unavailable.</p>"
    yield f"""<h2><span>01</span> People and evidence · {len(rows)}</h2>
    <section><table><thead><tr><th>ID</th><th>Name</th><th>Function and organization</th>
    <th>Organization relation</th><th>Manager</th><th>Quotes and inference</th></tr></thead><tbody>"""
    for group in batched(rows.values(), ROW_BATCH):
        yield "".join(table_row(row, rows, organization) for row in group)
    yield "</tbody></table></section>"
    yield from mention_table(snapshot, rows)
    yield """<h2><span>03</span> Organization chart</h2>
    <p>Each line connects a manager to a direct report below. A person without a line above has no confirmed manager in this revision.</p><section>"""
    yield graph(rows)
    yield "</section></body></html>"
