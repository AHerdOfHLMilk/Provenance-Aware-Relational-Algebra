"""PostgreSQL connectivity for the provenance middleware."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import psycopg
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


class PostgresExecutor:
    """Small wrapper around psycopg for executing rewritten SQL."""

    def __init__(self, config: PostgresConfig) -> None:
        self.config = config

    @classmethod
    def from_env(cls) -> "PostgresExecutor":
        return cls(PostgresConfig.from_env())

    def fetch_all(self, sql: str) -> list[dict[str, Any]]:
        with psycopg.connect(**self.config.to_connection_kwargs(), row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                return list(cursor.fetchall())
