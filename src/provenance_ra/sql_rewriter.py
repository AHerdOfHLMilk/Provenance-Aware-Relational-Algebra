"""SQL rewriting middleware for provenance-aware query execution."""

from __future__ import annotations

from dataclasses import dataclass

from ._vendor import ensure_vendor_path

ensure_vendor_path()

from sqlglot import exp, parse_one  # noqa: E402


@dataclass(frozen=True)
class RewrittenQuery:
    """Container for rewritten SQL and output columns."""

    sql: str
    output_columns: tuple[str, ...]


class SQLRewriteError(ValueError):
    """Raised when the input SQL falls outside the supported project subset."""


class ProvenanceSQLRewriter:
    """Rewrite restricted SQL queries to carry Boolean provenance in `_prov`."""

    def __init__(self, prov_column: str = "_prov", dialect: str = "postgres") -> None:
        self.prov_column = prov_column
        self.dialect = dialect

    def rewrite(self, sql: str) -> RewrittenQuery:
        expression = parse_one(sql, read=self.dialect)
        return self._rewrite_expression(expression)

    def _rewrite_expression(self, expression: exp.Expression) -> RewrittenQuery:
        if isinstance(expression, exp.Select):
            return self._rewrite_select(expression)
        if isinstance(expression, exp.Union):
            return self._rewrite_union(expression)
        raise SQLRewriteError(
            f"Unsupported top-level SQL node: {type(expression).__name__}. "
            "Only SELECT and UNION ALL are supported."
        )

    def _rewrite_union(self, expression: exp.Union) -> RewrittenQuery:
        if expression.args.get("distinct") is not False:
            raise SQLRewriteError("Only UNION ALL is supported. Use UNION ALL, not UNION DISTINCT.")

        left = self._rewrite_expression(expression.left)
        right = self._rewrite_expression(expression.right)

        if len(left.output_columns) != len(right.output_columns):
            raise SQLRewriteError("Both UNION ALL branches must project the same number of columns.")

        alias = "union_input"
        projected_refs = [self._qualified_column(alias, column) for column in left.output_columns]
        projection_sql = [
            f"{column_sql} AS {self._identifier_sql(column_name)}"
            for column_name, column_sql in zip(left.output_columns, projected_refs)
        ]
        provenance_sql = self._aggregate_or_sql(self._qualified_column(alias, self.prov_column))

        sql = (
            f"SELECT {', '.join(projection_sql)}, {provenance_sql} "
            f"FROM ({left.sql} UNION ALL {right.sql}) AS {self._identifier_sql(alias)} "
            f"GROUP BY {', '.join(projected_refs)}"
        )
        return RewrittenQuery(sql=sql, output_columns=left.output_columns)

    def _rewrite_select(self, expression: exp.Select) -> RewrittenQuery:
        is_distinct = expression.args.get("distinct") is not None
        self._validate_select(expression)

        projection_items, group_by_items, output_columns = self._extract_projection_items(expression)
        from_sql, provenance_sources = self._render_from_and_joins(expression)

        if is_distinct:
            # Deduplication maps every output tuple to semiring.one (the constant 'true').
            # Any provenance formula accumulated from earlier pipeline stages (joins,
            # cross products, projections) is intentionally discarded — the output
            # tuple is simply marked as present, which is the correct set semantics.
            provenance_sql = f"'true' AS {self._identifier_sql(self.prov_column)}"
        else:
            provenance_sql = self._aggregate_or_sql(self._build_and_expression(provenance_sources))

        sql_parts = [f"SELECT {', '.join(projection_items)}, {provenance_sql}", from_sql]

        where_clause = expression.args.get("where")
        if where_clause is not None:
            sql_parts.append(f"WHERE {where_clause.this.sql(dialect=self.dialect)}")

        sql_parts.append(f"GROUP BY {', '.join(group_by_items)}")
        return RewrittenQuery(sql=" ".join(sql_parts), output_columns=tuple(output_columns))

    def _validate_select(self, expression: exp.Select) -> None:
        unsupported = {
            "group": expression.args.get("group"),
            "having": expression.args.get("having"),
            "order": expression.args.get("order"),
            "limit": expression.args.get("limit"),
            "offset": expression.args.get("offset"),
            "qualify": expression.args.get("qualify"),
            "with": expression.args.get("with_"),
        }
        used_unsupported = [name for name, value in unsupported.items() if value is not None]
        if used_unsupported:
            raise SQLRewriteError(
                f"Unsupported SELECT features: {', '.join(used_unsupported)}. "
                "Keep queries within selection, projection, join, CROSS JOIN, and UNION ALL."
            )

        if expression.args.get("from_") is None:
            raise SQLRewriteError("Every supported SELECT must include a FROM clause.")

        for join in expression.args.get("joins") or []:
            if join.args.get("side") is not None or join.args.get("kind") not in (None, "INNER", "CROSS"):
                raise SQLRewriteError("Only INNER JOIN ... ON ... and CROSS JOIN are supported.")

    def _extract_projection_items(
        self,
        expression: exp.Select,
    ) -> tuple[list[str], list[str], list[str]]:
        projection_items: list[str] = []
        group_by_items: list[str] = []
        output_columns: list[str] = []

        for item in expression.expressions:
            if list(item.find_all(exp.AggFunc)):
                raise SQLRewriteError("User-supplied aggregate functions are outside the project scope.")
            if isinstance(item, exp.Star) or list(item.find_all(exp.Star)):
                raise SQLRewriteError("SELECT * is not supported. Project columns explicitly.")

            output_name = item.output_name
            if not output_name:
                raise SQLRewriteError(
                    f"Projection expression '{item.sql(dialect=self.dialect)}' needs an alias."
                )
            if output_name == self.prov_column:
                raise SQLRewriteError(
                    f"Projection alias '{self.prov_column}' is reserved for provenance output."
                )

            projection_items.append(item.sql(dialect=self.dialect))
            group_by_items.append(
                item.this.sql(dialect=self.dialect) if isinstance(item, exp.Alias) else item.sql(dialect=self.dialect)
            )
            output_columns.append(output_name)

        return projection_items, group_by_items, output_columns

    def _render_from_and_joins(self, expression: exp.Select) -> tuple[str, list[str]]:
        from_expression = expression.args["from_"]
        source_sql, source_prov = self._render_source(from_expression.this)

        sql_fragments = [f"FROM {source_sql}"]
        provenance_sources = [source_prov]

        for join in expression.args.get("joins") or []:
            join_sql, join_prov = self._render_source(join.this)

            if join.args.get("on") is not None:
                on_sql = join.args["on"].sql(dialect=self.dialect)
                sql_fragments.append(f"JOIN {join_sql} ON {on_sql}")
            elif join.args.get("kind") == "CROSS":
                sql_fragments.append(f"CROSS JOIN {join_sql}")
            else:
                raise SQLRewriteError(
                    "Only JOIN ... ON ... and CROSS JOIN are supported. "
                    "Provide an ON condition or use CROSS JOIN explicitly."
                )

            provenance_sources.append(join_prov)

        return " ".join(sql_fragments), provenance_sources

    def _render_source(self, source: exp.Expression) -> tuple[str, str]:
        if isinstance(source, exp.Table):
            alias = source.alias_or_name
            return source.sql(dialect=self.dialect), self._qualified_column(alias, self.prov_column)

        if isinstance(source, exp.Subquery):
            alias = source.alias_or_name
            if not alias:
                raise SQLRewriteError("Subqueries in FROM/JOIN must use an alias.")

            rewritten = self._rewrite_expression(source.this)
            sql = f"({rewritten.sql}) AS {self._identifier_sql(alias)}"
            return sql, self._qualified_column(alias, self.prov_column)

        raise SQLRewriteError(
            f"Unsupported FROM/JOIN source: {type(source).__name__}. "
            "Use base tables or aliased subqueries."
        )

    def _aggregate_or_sql(self, expression_sql: str) -> str:
        return f"string_agg(DISTINCT {expression_sql}, ' OR ') AS {self._identifier_sql(self.prov_column)}"

    def _build_and_expression(self, provenance_sources: list[str]) -> str:
        if not provenance_sources:
            raise SQLRewriteError("Internal rewrite error: no provenance sources found.")
        if len(provenance_sources) == 1:
            return provenance_sources[0]

        pieces = ["'('"]
        for index, source_sql in enumerate(provenance_sources):
            if index > 0:
                pieces.append("' AND '")
            pieces.append(source_sql)
        pieces.append("')'")
        return "(" + " || ".join(pieces) + ")"

    def _qualified_column(self, alias: str, column_name: str) -> str:
        return exp.column(column_name, table=alias).sql(dialect=self.dialect)

    def _identifier_sql(self, identifier: str) -> str:
        return exp.to_identifier(identifier).sql(dialect=self.dialect)
