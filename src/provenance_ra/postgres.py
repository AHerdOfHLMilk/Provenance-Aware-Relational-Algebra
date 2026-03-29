"""PostgreSQL connectivity for the provenance middleware."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Iterable

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


@dataclass(frozen=True)
class PostgresConfig:
    """Connection parameters for the PostgreSQL backend."""

    dbname: str
    user: str | None = None
    password: str | None = None
    host: str | None = None
    port: int | None = None

    @classmethod
    def from_env(cls) -> "PostgresConfig":
        database = os.getenv("PGDATABASE")
        if not database:
            raise ValueError("PGDATABASE is not set. Export PG* variables or use .env.example.")

        port = os.getenv("PGPORT")
        return cls(
            dbname=database,
            user=os.getenv("PGUSER"),
            password=os.getenv("PGPASSWORD"),
            host=os.getenv("PGHOST"),
            port=int(port) if port else None,
        )

    def to_connection_kwargs(self) -> dict[str, Any]:
        values: dict[str, Any] = {"dbname": self.dbname}
        if self.user is not None:
            values["user"] = self.user
        if self.password is not None:
            values["password"] = self.password
        if self.host is not None:
            values["host"] = self.host
        if self.port is not None:
            values["port"] = self.port
        return values


def discover_instrumented_probability_tables(
    connection: psycopg.Connection[Any],
    *,
    schema: str = "public",
) -> list[tuple[str, str]]:
    """Return tables that expose both `_prov` and `probability` columns."""

    query = """
        SELECT table_schema, table_name
        FROM information_schema.columns
        WHERE table_schema = %s
          AND column_name IN ('_prov', 'probability')
        GROUP BY table_schema, table_name
        HAVING COUNT(DISTINCT column_name) = 2
        ORDER BY table_name
    """
    with connection.cursor() as cursor:
        cursor.execute(query, (schema,))
        return [(table_schema, table_name) for table_schema, table_name in cursor.fetchall()]


def fetch_event_probabilities(
    connection: psycopg.Connection[Any],
    event_names: Iterable[str],
    *,
    schema: str = "public",
    instrumented_tables: list[tuple[str, str]] | None = None,
) -> dict[str, float]:
    """Resolve provenance event variables to tuple probabilities from instrumented tables."""

    requested_events = sorted({name for name in event_names if name})
    if not requested_events:
        return {}

    tables = instrumented_tables or discover_instrumented_probability_tables(connection, schema=schema)
    if not tables:
        raise ValueError(
            f"No instrumented probability tables were found in schema '{schema}'. "
            "Expected tables with both `_prov` and `probability` columns."
        )

    discovered_probabilities: dict[str, float] = {}
    with connection.cursor() as cursor:
        for table_schema, table_name in tables:
            query = sql.SQL(
                "SELECT _prov, probability FROM {}.{} WHERE _prov = ANY(%s)"
            ).format(sql.Identifier(table_schema), sql.Identifier(table_name))
            cursor.execute(query, (requested_events,))

            for event_name, probability in cursor.fetchall():
                if probability is None:
                    raise ValueError(
                        f"Tuple event '{event_name}' has NULL probability in {table_schema}.{table_name}."
                    )
                if event_name in discovered_probabilities and discovered_probabilities[event_name] != float(probability):
                    raise ValueError(
                        f"Duplicate provenance event '{event_name}' was found with conflicting probabilities. "
                        "Event variables must be globally unique across instrumented tables."
                    )
                discovered_probabilities[event_name] = float(probability)

    missing_events = sorted(set(requested_events) - set(discovered_probabilities))
    if missing_events:
        raise KeyError(
            "Missing tuple probabilities for provenance events: "
            + ", ".join(missing_events)
        )

    return discovered_probabilities


class PostgresExecutor:
    """Small wrapper around psycopg for executing rewritten SQL."""

    def __init__(self, config: PostgresConfig) -> None:
        self.config = config

    @classmethod
    def from_env(cls) -> "PostgresExecutor":
        return cls(PostgresConfig.from_env())

    def connect(self, *, row_factory: Any = dict_row) -> psycopg.Connection[Any]:
        """Open a PostgreSQL connection using the stored configuration."""

        return psycopg.connect(**self.config.to_connection_kwargs(), row_factory=row_factory)

    def fetch_all(self, sql: str) -> list[dict[str, Any]]:
        with self.connect(row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                return list(cursor.fetchall())

    def discover_instrumented_probability_tables(self, *, schema: str = "public") -> list[tuple[str, str]]:
        """Inspect PostgreSQL and return tables usable for probabilistic evaluation."""

        with self.connect(row_factory=None) as connection:
            return discover_instrumented_probability_tables(connection, schema=schema)

    def fetch_event_probabilities(
        self,
        event_names: Iterable[str],
        *,
        schema: str = "public",
    ) -> dict[str, float]:
        """Look up event probabilities by provenance variable name."""

        with self.connect(row_factory=None) as connection:
            return fetch_event_probabilities(connection, event_names, schema=schema)
