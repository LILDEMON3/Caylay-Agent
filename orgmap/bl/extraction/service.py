"""Tier: BL · Phase 4 · Finish each date batch before dispatching the next one."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from functools import partial

import structlog

from orgmap.bl.extraction.chunks import chunks, merge, restore_ids
from orgmap.bl.extraction.constants import DEFAULT_PROMPT
from orgmap.bl.extraction.schema import (
    default_catalog,
    instructions,
    output_model,
    validate_extraction,
)
from orgmap.dal.interfaces.extraction import ExtractionStore, UsageStore, VersionSource
from orgmap.dal.interfaces.llm import LLMClient
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.logging import log_context
from orgmap.shared.models.extraction import Batch, Catalog, Conversation, Extraction
from orgmap.shared.models.scope import RunScope
from orgmap.shared.tracing import Tracer

__all__ = ["DEFAULT_PROMPT", "default_catalog", "output_model", "Predictor", "Extractor", "Usage"]


class Program:
    def __init__(self, prompt: str, catalog: Catalog, settings: ModelSettings) -> None:
        self.output = output_model(catalog)
        self.instructions = instructions(prompt, catalog, self.output)
        self.cap = settings.input_cap - len(self.instructions.encode())
        self.overlap = settings.overlap
        model = settings.require("extractor")
        fingerprint = [self.instructions, self.cap, self.overlap, model.model, model.base_url]
        self.version = hashlib.sha256(json.dumps(fingerprint).encode()).hexdigest()


class Predictor:
    def __init__(self, store: ExtractionStore, llm: LLMClient, settings: ModelSettings) -> None:
        self.store = store
        self.llm = llm
        self.settings = settings

    def predict(
        self, scope: RunScope, prompt: str, catalog: Catalog, conversation_id: str
    ) -> Extraction:
        """Candidate evaluation uses real calls without replacing production claims."""
        return self.extract(
            scope, Program(prompt, catalog, self.settings), self.store.get(scope, conversation_id)
        )

    def extract(self, scope: RunScope, program: Program, conversation: Conversation) -> Extraction:
        result = Extraction.model_validate({name: [] for name in Extraction.model_fields})
        for content, tags in chunks(conversation, program.cap, program.overlap):
            part = self.llm.complete(
                scope,
                role="extractor",
                purpose="conversation_extractor",
                prompt_version=program.version,
                system=program.instructions,
                content=content,
                output=program.output,
                validate=partial(validate_extraction, tags=tags),
            )
            merge(result, part)
        validate_extraction(result, set(conversation.tags))
        return restore_ids(conversation, result)


class Extractor:
    def __init__(self, versions: VersionSource, predictor: Predictor, tracer: Tracer) -> None:
        self.versions = versions
        self.predictor = predictor
        self.tracer = tracer

    def _pin(self, scope: RunScope, kind: str, name: str, default: str) -> str:
        body = self.versions.pinned(scope, kind, name)
        if body is None:
            self.versions.pin_default(scope, kind, name, default)
            return default
        return body

    def run(self, scope: RunScope, payload: dict) -> None:
        prompt = self._pin(scope, "prompt", "extractor", DEFAULT_PROMPT)
        catalog = self._pin(scope, "catalog", "organization", default_catalog().model_dump_json())
        settings = self.predictor.settings
        program = Program(prompt, Catalog.model_validate_json(catalog), settings)
        store = self.predictor.store
        store.begin(scope, program.version, json.dumps(program.output.model_json_schema()))
        with ThreadPoolExecutor(max_workers=settings.parallelism) as workers:
            while page := store.page(scope, program.version, settings.parallelism):
                tasks = [
                    workers.submit(copy_context().run, self._one, scope, program, conversation)
                    for conversation in page
                ]
                for task in tasks:
                    task.result()

    def _one(self, scope: RunScope, program: Program, conversation: Conversation) -> None:
        with log_context(scope, stage="extract", conversation_id=conversation.conversation_id):
            with self.tracer.span("conversation_extractor") as trace_id:
                output = self.predictor.extract(scope, program, conversation)
                self.predictor.store.save(
                    scope,
                    Batch(
                        conversation=conversation,
                        output=output,
                        prompt_version=program.version,
                        trace_id=trace_id,
                    ),
                )
                structlog.get_logger().info("conversation_extracted", outcome="success")


class Usage:
    def __init__(self, store: UsageStore) -> None:
        self.store = store

    def report(self, scope: RunScope) -> list[dict]:
        return self.store.usage(scope)
