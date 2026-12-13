"""Tier: DAL · Interpret source turn formats while preserving source order and text."""

from collections.abc import Iterator
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field, JsonValue

from orgmap.dal.gateways.sources.constants import LABEL, SENTENCES, SIDES
from orgmap.dal.interfaces.ingestion import SourceError
from orgmap.shared.models.ingestion import Conversation, Segment, Transcript


class Turn(BaseModel):
    text: str
    speaker: str | int | None = Field(
        default=None, validation_alias=AliasChoices("speaker_side", "speaker")
    )
    speaker_account: str | None = None
    start_offset_s: float | None = None


def turns(content: JsonValue) -> Iterator[Turn]:
    if isinstance(content, dict):
        for key in ("turns", "segments", "transcript", "text"):
            if key in content:
                yield from turns(content[key])
                return
        raise SourceError("Unrecognised transcript object")
    if isinstance(content, list):
        for item in content:
            yield Turn(text=item) if isinstance(item, str) else Turn.model_validate(item)
        return
    if not isinstance(content, str):
        raise SourceError("Expected transcript text or a list of turns")
    lines = content.splitlines()
    if any(LABEL.match(line.strip()) for line in lines):
        for line in lines:
            match = LABEL.match(line.strip())
            if match:
                yield Turn(text=match.group(2), speaker=match.group(1))
            elif line.strip():
                yield Turn(text=line)
    else:
        for part in SENTENCES.split(content):
            if part.strip():
                yield Turn(text=part)


class AutoNormaliser:
    def normalise(self, conversation: Conversation, raw: Transcript) -> list[Segment]:
        segments = []
        cid = conversation.conversation_id
        accounts = {"a": conversation.account_a, "b": conversation.account_b}
        for i, turn in enumerate(turns(raw.content)):
            side: Literal["a", "b", "unknown"] = "unknown"
            if turn.speaker_account:
                if turn.speaker_account not in accounts.values():
                    raise SourceError("Speaker account outside conversation")
                side = "a" if turn.speaker_account == accounts["a"] else "b"
            else:
                code = SIDES.get(str(turn.speaker).lower())
                if code == "a":
                    side = "a"
                elif code == "b":
                    side = "b"
            segments.append(
                Segment(
                    msg_id=f"{cid}:{i}",
                    conversation_id=cid,
                    segment_index=i,
                    speaker_side=side,
                    speaker_account=accounts.get(side),
                    start_offset_s=turn.start_offset_s,
                    text=turn.text,
                )
            )
        return segments
