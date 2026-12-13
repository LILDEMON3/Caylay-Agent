"""Tier: BL · Resolve only agent-approved merges, including chains of prior merges."""

from orgmap.shared.models.results import AssemblyInput


def canonicalize(inputs: AssemblyInput) -> None:
    def final(person: str) -> str:
        seen = set()
        while person in inputs.aliases:
            if person in seen:
                raise ValueError("Cyclic person merge")
            seen.add(person)
            person = inputs.aliases[person]
        return person

    for account in inputs.seed_rounds:
        inputs.accounts.setdefault(account, account)
    inputs.accounts = {account: final(person) for account, person in inputs.accounts.items()}
    by_person: dict[str, dict[str, int | None]] = {}
    for account, person in inputs.accounts.items():
        by_person.setdefault(person, {})[account] = inputs.seed_rounds.get(account)
    for group in inputs.mentions or []:
        if group.person_id is not None:
            group.person_id = final(group.person_id)
            group.account_rounds = by_person.get(group.person_id, {})
    rounds: dict[str, int] = {}
    for account, number in inputs.seed_rounds.items():
        target = final(account)
        rounds[target] = min(number, rounds.get(target, number))
    inputs.seed_rounds = rounds
    pending: dict[str, list[str]] = {}
    for person, questions in inputs.unresolved.items():
        pending.setdefault(final(person), []).extend(questions)
    inputs.unresolved = pending
    for decision in inputs.decisions:
        decision.person_id = final(decision.person_id)
        if decision.question in {"manager", "reports"}:
            decision.value = final(decision.value)
            decision.alternatives = [final(value) for value in decision.alternatives]
