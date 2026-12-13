"""Tier: Presentation · Place existing reporting trees on a canvas without adding edges."""

import re
from collections import defaultdict
from html import escape
from math import isqrt

from . import constants as c
from .people import Person


def layout(rows: dict[str, Person]) -> dict[str, tuple[int, int]]:
    """Allocate one column per leaf and wrap disconnected components onto new rows."""
    children: dict[str, list[str]] = defaultdict(list)
    roots = []
    for person, row in rows.items():
        if row.parent is None or row.parent not in rows:
            roots.append(person)
        else:
            children[row.parent].append(person)
    order = roots.copy()
    for person in order:
        order.extend(children[person])
    if len(order) != len(rows):
        raise ValueError("Invalid reporting cycle in saved result")
    widths: dict[str, int] = {}
    for key in reversed(order):
        widths[key] = sum(widths[child] for child in children[key]) or 1
    positions = {}
    columns = max(c.MIN_COLUMNS, isqrt(len(rows)))
    left = top = bottom = 0
    for root in sorted(roots, key=lambda p: -widths[p]):
        if left and left + widths[root] > columns:
            left, top = 0, bottom + 1
        stack = [(root, left, top)]
        while stack:
            person, column, depth = stack.pop()
            bottom = max(bottom, depth)
            x = (2 * column + widths[person] - 1) * (c.CARD_WIDTH + c.GAP_X) // 2
            positions[person] = (c.MARGIN + x, c.MARGIN + depth * (c.CARD_HEIGHT + c.GAP_Y))
            for child in children[person]:
                stack.append((child, column, depth + 1))
                column += widths[child]
        left += widths[root]
    return positions


def xml(text: str) -> str:
    return escape(re.sub(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", text))


def short(text: str) -> str:
    return xml(text if len(text) <= c.TEXT_LIMIT else text[: c.TEXT_LIMIT - 1] + "…")


def graph(rows: dict[str, Person]) -> str:
    positions = layout(rows)
    width = max((x for x, _ in positions.values()), default=c.MARGIN) + c.CARD_WIDTH + c.MARGIN
    height = max((y for _, y in positions.values()), default=c.MARGIN) + c.CARD_HEIGHT + c.MARGIN
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Arial, sans-serif">',
        "<title>Organization chart · Managers above direct reports</title>",
        '<rect width="100%" height="100%" fill="#f1f4fc"/>',
    ]
    if not rows:
        parts.append('<text x="24" y="64">No people in this revision</text>')
    for person, (x, y) in positions.items():
        manager = rows[person].parent
        if manager is None or manager not in positions:
            continue
        px, py = positions[manager]
        parts.append(
            f'<path d="M{px + c.CARD_WIDTH // 2} {py + c.CARD_HEIGHT} V{y - c.GAP_Y // 2} H{x + c.CARD_WIDTH // 2} V{y}" fill="none" stroke="#425ad9" stroke-width="2"/>'
        )
    for person, (x, y) in positions.items():
        row = rows[person]
        role = row.values.get("function") or row.values.get("relation_to_unit", c.UNKNOWN)
        parts.append(f"""<g transform="translate({x} {y})">
        <title>{xml(row.title)} · {xml(role)}</title>
        <rect width="{c.CARD_WIDTH}" height="{c.CARD_HEIGHT}" rx="9" fill="white" stroke="#b5c3ed"/>
        <path d="M1 15V69" stroke="#273cff" stroke-width="4"/>
        <text x="15" y="25" font-size="15" font-weight="bold" fill="#080d54">{short(row.name)}</text>
        <text x="15" y="47" font-size="13" fill="#273cff">{short(role)}</text>
        <text x="15" y="68" font-size="12" fill="#49567a">{short(row.identifier)}</text>
        </g>""")
    return "".join(parts) + "</svg>"
