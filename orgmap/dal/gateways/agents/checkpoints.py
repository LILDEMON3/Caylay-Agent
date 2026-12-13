"""Tier: DAL · LangGraph needs autocommit and an explicit, verified schema per connection."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.store.postgres.aio import AsyncPostgresStore
from psycopg import AsyncConnection, sql
from psycopg.rows import DictRow, dict_row
from sqlalchemy import URL

from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.shared.errors import ConfigurationError, DatabaseRoutingError
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.sql.constants import POSTGRES

SQL = POSTGRES / "checkpoints"


@asynccontextmanager
async def connection(scope: OrganizationScope, url: URL) -> AsyncIterator[AsyncConnection[DictRow]]:
    async with await AsyncConnection.connect(
        host=url.host,
        port=url.port,
        user=url.username,
        dbname=url.database,
        password=url.password,
        autocommit=True,
        row_factory=dict_row,
        prepare_threshold=0,
        options=f"-c search_path={scope.env},pg_temp",
    ) as conn:
        check = await conn.execute(sql.SQL((SQL / "check.sql").read_text()))
        route = await check.fetchone()
        if route != dict(target=scope.env, db=url.database, login=url.username):
            raise DatabaseRoutingError("Checkpoint route does not match the registered schema")
        yield conn


async def install(scope: OrganizationScope, url: URL, runtime: str) -> None:
    """Only the migration login can create the library's tables and indexes."""
    async with connection(scope, url) as conn:
        await AsyncPostgresSaver(conn).setup()
        await AsyncPostgresStore(conn).setup()
        grants = sql.SQL((SQL / "grant.sql").read_text()).format(sql.Identifier(runtime))
        await conn.execute(grants)


class PostgresThreads:
    def __init__(self, db: PostgresConnections) -> None:
        self.db = db

    @asynccontextmanager
    async def open(
        self, scope: RunScope, digest: str
    ) -> AsyncIterator[tuple[AsyncPostgresSaver, AsyncPostgresStore]]:
        with self.db.organization(scope) as tx:
            self.db.fence(tx, scope)
            if not tx.scalar(statement(SQL / "hash.sql"), dict(run_id=scope.run_id, digest=digest)):
                raise ConfigurationError("Research configuration changed after the run was pinned")
            url = tx.engine.url
        async with connection(scope, url) as conn:
            serializer = JsonPlusSerializer(allowed_msgpack_modules=None)
            yield AsyncPostgresSaver(conn, serde=serializer), AsyncPostgresStore(conn)
