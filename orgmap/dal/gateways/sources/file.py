"""Tier: DAL · Scan read-only organization exports in bounded pages, including quoted CSV."""

import csv
import json
from collections.abc import Iterable, Iterator
from hashlib import sha256
from itertools import batched, islice
from typing import Any

from orgmap.dal.interfaces.ingestion import SourceError
from orgmap.shared.models.ingestion import (
    Communication,
    IngestionSettings,
    Page,
    Source,
    SyncPlan,
    Transcript,
)
from orgmap.shared.models.scope import RunScope


class FileAdapter:
    def __init__(self, scope: RunScope, source: Source, settings: IngestionSettings) -> None:
        root = settings.root
        if root is None or not root.is_absolute():
            raise SourceError("An absolute source mount is required")
        # The organization is opaque. Encoding it avoids both traversal and name collisions.
        path = (
            root.resolve()
            / sha256(scope.organization_id.encode()).hexdigest()
            / scope.env
            / source.resource
        )
        if path.resolve() != path or not path.is_file() or path.suffix not in {".csv", ".jsonl"}:
            raise SourceError("Expected a regular CSV or JSONL file inside the scoped mount")
        self.path = path
        self.settings = settings

    def _rows(self, skip: int) -> Iterator[dict[str, Any]]:
        with self.path.open(encoding="utf-8-sig", newline="") as stream:
            records: Iterable[dict[str, Any]]
            if self.path.suffix == ".csv":
                csv.field_size_limit(self.settings.max_response_bytes)
                records = csv.DictReader(stream, strict=True)
            else:
                records = (json.loads(line) for line in stream if line.strip())
            for row in islice(records, skip, None):
                if not isinstance(row, dict) or None in row:
                    raise SourceError("Expected one object per record")
                yield row

    def pages(self, accounts: list[str], cursor: str | None, plan: SyncPlan) -> Iterator[Page]:
        offset = int(cursor or 0)
        requested = set(accounts)
        for block in batched(self._rows(offset), self.settings.page_size):
            offset += len(block)
            records = [item for item in block if item.get("account_a") in requested]
            original = json.dumps(records)
            rows = []
            for entry in records:
                for field in ("endpoint_a", "endpoint_b"):
                    if entry.get(field) == "":
                        entry[field] = None
                rows.append(Communication.model_validate(entry))
            yield Page(rows=rows, next_cursor=str(offset), body=original)
        yield Page(rows=[], body="[]", watermark=str(offset))

    def read(self, requested: Iterable[str], cursor: str | None) -> Iterator[Transcript]:
        # A single sequential scan avoids building an in-memory map of every transcript.
        # The service checks each ID against the durable transcript jobs before saving it.
        offset = int(cursor or 0)
        for index, entry in enumerate(self._rows(offset), start=offset + 1):
            content = entry["transcript"]
            if self.path.suffix == ".csv" and content.lstrip().startswith(("[{", "[]", '["', "{")):
                content = json.loads(content)
            yield Transcript(
                conversation_id=entry["conversation_id"],
                content=content,
                body=json.dumps(entry),
                next_cursor=str(index),
            )
