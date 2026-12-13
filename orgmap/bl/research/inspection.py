"""Tier: BL · Stage 7 builds bounded dossiers and delegates rendering and graph calculations."""

from collections import defaultdict

from orgmap.bl.graph.service import GraphService
from orgmap.bl.preparation.service import PreparationService
from orgmap.dal.interfaces.research import ResearchStore
from orgmap.shared.models.graph import GraphQuery
from orgmap.shared.models.research import Data, Result, Transcript
from orgmap.shared.models.scope import RunScope

from .constants import GRAPH_RANKS
from .evidence import require_person


class Inspection:
    def __init__(
        self, store: ResearchStore, graph: GraphService, prepare: PreparationService
    ) -> None:
        self.store = store
        self.graph = graph
        self.prepare = prepare

    def dossier(self, scope: RunScope, person: str) -> Result:
        with self.store.transaction(scope) as tx:
            require_person(tx, person)
            fields = (
                "person",
                "observation",
                "contacts",
                "managers",
                "shared",
                "acts",
                "conflicts",
            )
            details: Data = {name: tx.rows(name, person=person) for name in fields}
            details["mentions"] = tx.rows("mentions", person=person, cluster=None, offset=0, cap=10)
            claims: dict[str, list[Data]] = defaultdict(list)
            for row in tx.rows("claims", person=person):
                claims[row["type"]].append(row)
            details["claims"] = dict(claims)
        if details["observation"]:
            for metric in GRAPH_RANKS:
                response = self.graph.query(scope, GraphQuery(tool=metric, account=person))
                details[metric] = [row for row in response.rows if row.get("account") == person]
        return Result(details=details)

    def transcript(self, scope: RunScope, request: Transcript) -> Result:
        if request.pair:
            page = self.prepare.pair(scope, *request.pair, request.offset, request.token_cap)
            return Result(details=page.model_dump(mode="json"))
        # The byte cap conservatively bounds tokens and preserves a character offset.
        texts = []
        for session in request.session_ids or []:
            result = self.prepare.render(scope, session)
            if result:
                texts.append(result.rendered + "\n" + str(result.tags))
        full = "\n".join(texts)
        page_text = full[request.offset :].encode()[: request.token_cap].decode(errors="ignore")
        end = request.offset + len(page_text)
        return Result(details={"text": page_text, "next_offset": end if end < len(full) else None})
