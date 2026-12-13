"""Tier: Presentation · Report vocabulary, SVG dimensions and file formats."""

QUESTIONS = {
    "identity": "Name",
    "function": "Function",
    "unit": "Unit",
    "relation_to_unit": "Organization relation",
    "level": "Level",
    "manager": "Manager",
    "reports": "Direct report",
    "works_on": "Work",
}
UNKNOWN = "Unresolved"
CARD_WIDTH = 244
CARD_HEIGHT = 84
GAP_X = 20
GAP_Y = 48
MARGIN = 24
MIN_COLUMNS = 4
ROW_BATCH = 32
TEXT_LIMIT = 25
HTML = "text/html"
SVG = "image/svg+xml"
HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
}
