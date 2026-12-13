"""Tier: BL · Phase 4 · Split at renderer boundaries while preserving stable message tags."""

from collections.abc import Iterator

from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.extraction import Conversation, Extraction


def chunks(conversation: Conversation, cap: int, overlap: int) -> Iterator[tuple[str, set[str]]]:
    """UTF-8 bytes deliberately overestimate token count for byte-fallback tokenizers."""
    if len(conversation.rendered.encode()) <= cap:
        yield conversation.rendered, set(conversation.tags)
        return
    header, *lines = conversation.rendered.rstrip("\n").split("\n")
    budget = cap - len(header.encode())
    lengths = [len(line.encode()) + 1 for line in lines]
    if not lengths or max(lengths) > budget:
        raise ConfigurationError("A segment exceeds the extractor input cap")
    start = 0
    covered = 0
    while covered < len(lines):
        while sum(lengths[start : covered + 1]) > budget:
            start += 1
        remaining = budget
        end = start
        while end < len(lines) and lengths[end] <= remaining:
            remaining -= lengths[end]
            end += 1
        block = lines[start:end]
        tags = {line.split("]", 1)[0].lstrip("[") for line in block}
        if len(tags) != len(block) or not tags.issubset(conversation.tags):
            raise ConfigurationError("Unexpected segment rendering")
        yield "\n".join([header, *block]), tags
        covered = end
        start = max(start + 1, covered - overlap)


def merge(target: Extraction, output: Extraction) -> None:
    """The later window can revise the act. Ignore claims supported only by old segments."""
    acts = {act.msg_id: act for act in target.dialogue_acts}
    for section in Extraction.model_fields:
        if section != "dialogue_acts":
            getattr(target, section).extend(
                claim
                for claim in getattr(output, section)
                if any(citation.msg_id not in acts for citation in claim.evidence)
            )
    acts.update({act.msg_id: act for act in output.dialogue_acts})
    target.dialogue_acts = list(acts.values())


def restore_ids(conversation: Conversation, output: Extraction) -> Extraction:
    """The compact prompt aliases must never become account or message identifiers."""
    accounts = {"a": conversation.account_a, "b": conversation.account_b}
    for section in Extraction.model_fields:
        if section == "dialogue_acts":
            continue
        for claim in getattr(output, section):
            claim.subject = accounts.get(claim.subject.lower(), claim.subject)
            if claim.object:
                claim.object = accounts.get(claim.object.lower(), claim.object)
            for item in claim.evidence:
                item.msg_id = conversation.tags[item.msg_id]
    for act in output.dialogue_acts:
        act.msg_id = conversation.tags[act.msg_id]
    return output
