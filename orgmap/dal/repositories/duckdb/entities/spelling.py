"""Tier: DAL · Optional Splink blocking operates only on distinct surface spellings."""

from collections.abc import Iterable

import duckdb

from orgmap.dal.repositories.duckdb.entities.statements import sql


class SplinkSpellings:
    def pairs(self, keys: set[str]) -> Iterable[tuple[str, str]]:
        from splink import DuckDBAPI, Linker, SettingsCreator, block_on

        # A private memory database keeps Splink's auxiliary relations out of the workspace.
        with duckdb.connect(config={"enable_external_access": "false"}) as db:
            db.execute(sql("spellings"))
            db.executemany(sql("insert_surface"), [(key, key[:1]) for key in sorted(keys)])
            dataset = DuckDBAPI(connection=db).register("surfaces")
            settings = SettingsCreator(
                link_type="dedupe_only",
                blocking_rules_to_generate_predictions=[block_on("initial")],
            )
            links = Linker(dataset, settings, log_level=None).inference.deterministic_link()
            relation = links.as_duckdbpyrelation().project("unique_id_l, unique_id_r")
            for left, right in relation.fetchall():
                yield left, right
