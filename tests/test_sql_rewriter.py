"""Tests for the SQL rewriting middleware."""

from provenance_ra import ProvenanceSQLRewriter, SQLRewriteError, simplify_provenance_text


def _normalize(sql: str) -> str:
    return " ".join(sql.split())


def test_rewrite_simple_projection_query() -> None:
    rewritten = ProvenanceSQLRewriter().rewrite("SELECT city FROM users")
    sql = _normalize(rewritten.sql)

    assert rewritten.output_columns == ("city",)
    assert "SELECT city, string_agg(DISTINCT users._prov, ' OR ') AS _prov" in sql
    assert "FROM users" in sql
    assert "GROUP BY city" in sql


def test_rewrite_join_query_uses_and_on_provenance() -> None:
    query = (
        "SELECT u.name, d.dept "
        "FROM users AS u JOIN dept AS d ON u.dept_id = d.id "
        "WHERE u.active = 1"
    )
    rewritten = ProvenanceSQLRewriter().rewrite(query)
    sql = _normalize(rewritten.sql)

    assert "FROM users AS u JOIN dept AS d ON u.dept_id = d.id" in sql
    assert "string_agg(DISTINCT ('(' || u._prov || ' AND ' || d._prov || ')'), ' OR ') AS _prov" in sql
    assert "WHERE u.active = 1" in sql
    assert "GROUP BY u.name, d.dept" in sql


def test_rewrite_union_all_query_groups_by_output_columns() -> None:
    rewritten = ProvenanceSQLRewriter().rewrite(
        "SELECT city FROM users UNION ALL SELECT city FROM customers"
    )
    sql = _normalize(rewritten.sql)

    assert rewritten.output_columns == ("city",)
    assert "UNION ALL" in sql
    assert "GROUP BY union_input.city" in sql
    assert "string_agg(DISTINCT union_input._prov, ' OR ') AS _prov" in sql


def test_select_star_is_rejected() -> None:
    rewriter = ProvenanceSQLRewriter()

    try:
        rewriter.rewrite("SELECT * FROM users")
    except SQLRewriteError as error:
        assert "SELECT * is not supported" in str(error)
    else:
        raise AssertionError("Expected SQLRewriteError for SELECT *")


def test_simplify_provenance_text_factors_common_terms() -> None:
    simplified = simplify_provenance_text("((r1 AND s1) OR (r2 AND s1))")
    assert simplified in {"(r1 OR r2) AND s1", "s1 AND (r1 OR r2)"}


def test_aliased_scalar_expression_is_supported() -> None:
    rewritten = ProvenanceSQLRewriter().rewrite("SELECT a * 2 AS doubled FROM ra_r")
    sql = _normalize(rewritten.sql)

    assert rewritten.output_columns == ("doubled",)
    assert "SELECT a * 2 AS doubled" in sql
    assert "GROUP BY a * 2" in sql


def test_unaliased_scalar_expression_is_rejected() -> None:
    rewriter = ProvenanceSQLRewriter()

    try:
        rewriter.rewrite("SELECT a * 2 FROM ra_r")
    except SQLRewriteError as error:
        assert "needs an alias" in str(error)
    else:
        raise AssertionError("Expected SQLRewriteError for unaliased scalar projection")


def test_with_clause_is_rejected() -> None:
    rewriter = ProvenanceSQLRewriter()

    try:
        rewriter.rewrite("WITH x AS (SELECT a FROM ra_r) SELECT a FROM x")
    except SQLRewriteError as error:
        assert "Unsupported SELECT features" in str(error)
    else:
        raise AssertionError("Expected SQLRewriteError for WITH clause")


def test_user_aggregate_is_rejected() -> None:
    rewriter = ProvenanceSQLRewriter()

    try:
        rewriter.rewrite("SELECT COUNT(*) AS c FROM ra_r")
    except SQLRewriteError as error:
        assert "aggregate functions are outside the project scope" in str(error)
    else:
        raise AssertionError("Expected SQLRewriteError for COUNT(*)")


# ---------------------------------------------------------------------------
# Cross product (CROSS JOIN) and deduplication (SELECT DISTINCT) rewrite tests
# ---------------------------------------------------------------------------


def test_rewrite_cross_join_uses_and_on_provenance() -> None:
    rewritten = ProvenanceSQLRewriter().rewrite(
        "SELECT r.a, s.b FROM ra_r AS r CROSS JOIN ra_s AS s"
    )
    sql = _normalize(rewritten.sql)

    assert rewritten.output_columns == ("a", "b")
    assert "CROSS JOIN ra_s AS s" in sql
    assert "r._prov" in sql
    assert "s._prov" in sql
    assert "AND" in sql
    assert "GROUP BY r.a, s.b" in sql


def test_rewrite_select_distinct_uses_true_provenance() -> None:
    rewritten = ProvenanceSQLRewriter().rewrite("SELECT DISTINCT a FROM ra_r")
    sql = _normalize(rewritten.sql)

    assert rewritten.output_columns == ("a",)
    assert "'true'" in sql
    assert "GROUP BY" in sql
    assert "string_agg" not in sql


def test_inner_join_without_on_is_rejected() -> None:
    import pytest

    rewriter = ProvenanceSQLRewriter()
    with pytest.raises(SQLRewriteError, match="CROSS JOIN"):
        rewriter.rewrite("SELECT r.a, s.b FROM ra_r AS r JOIN ra_s AS s")


def test_rewrite_cross_join_produces_exact_prov_formula() -> None:
    rewritten = ProvenanceSQLRewriter().rewrite(
        "SELECT r.a, s.b FROM ra_r AS r CROSS JOIN ra_s AS s"
    )
    sql = _normalize(rewritten.sql)

    assert "string_agg(DISTINCT ('(' || r._prov || ' AND ' || s._prov || ')'), ' OR ') AS _prov" in sql


def test_rewrite_select_distinct_over_cross_join_subquery() -> None:
    query = (
        "SELECT DISTINCT sub.a "
        "FROM (SELECT r.a, s.b FROM ra_r AS r CROSS JOIN ra_s AS s) AS sub"
    )
    rewritten = ProvenanceSQLRewriter().rewrite(query)
    sql = _normalize(rewritten.sql)

    assert rewritten.output_columns == ("a",)
    assert "'true'" in sql
    assert "GROUP BY sub.a" in sql
    assert "CROSS JOIN ra_s AS s" in sql
