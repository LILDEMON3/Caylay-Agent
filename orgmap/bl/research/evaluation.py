"""Tier: BL · Evaluate one candidate against a real dossier without closing a work item."""

import json
from hashlib import sha256

from orgmap.dal.interfaces.llm import LLMClient
from orgmap.shared.agent_config.prompts.review import EVALUATION, PRIVACY
from orgmap.shared.models.research import Data, Decision
from orgmap.shared.models.scope import RunScope

from .evidence import ResearchError
from .service import ResearchService
from .verdicts import catalog, validate


class Evaluation:
    def __init__(self, service: ResearchService, llm: LLMClient) -> None:
        self.service = service
        self.llm = llm

    def predict(
        self, scope: RunScope, person_id: str, question: str, kind: str, name: str, body: str
    ) -> Data:
        options = catalog(self.service.review.versions, scope)
        dossier = self.service.inspection.dossier(scope, person_id)
        system = EVALUATION.format(kind=kind, name=name, body=body, privacy=PRIVACY)
        request = dict(
            person_id=person_id,
            question=question,
            catalog=options.model_dump(),
            dossier=dossier.details,
        )
        response = self.llm.complete(
            scope,
            role="researcher",
            purpose="evaluate_verdict",
            prompt_version=sha256(system.encode()).hexdigest(),
            system=system,
            content=json.dumps(request, default=str),
            output=Decision,
        )
        try:
            with self.service.store.transaction(scope) as tx:
                aligned = validate(tx, person_id, question, response, options, self.service.policy)
        except ResearchError as exc:
            return {"status": "rejected", "detail": str(exc)}
        return {
            **response.model_dump(),
            "evidence": aligned,
            "person_id": person_id,
            "question": question,
            "status": "accepted",
        }
