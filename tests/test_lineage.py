"""Unit tests for provenance parsing, simplification, and analysis."""

from provenance_ra import (
    analyze_result_rows,
    extract_provenance_variables,
    parse_provenance_expression,
    simplify_provenance_text,
)


def test_extract_provenance_variables_returns_sorted_unique_names() -> None:
    variables = extract_provenance_variables("((r2 AND s1) OR (r1 AND s1))")
    assert variables == ["r1", "r2", "s1"]


def test_parse_provenance_expression_handles_constants() -> None:
    expression = parse_provenance_expression("TRUE OR FALSE")
    assert str(expression) == "True"


def test_simplify_provenance_text_preserves_semantics() -> None:
    simplified = simplify_provenance_text("((r1 AND s1) OR (r2 AND s1))")
    assert simplified in {"(r1 OR r2) AND s1", "s1 AND (r1 OR r2)"}


def test_analyze_result_rows_reports_expression_size_metrics() -> None:
    analysis = analyze_result_rows(
        [
            {"a": 1, "_prov": "r1 OR r2"},
            {"a": 2, "_prov": "(r3 AND s1) OR (r4 AND s1)"},
        ]
    )

    assert analysis.row_count == 2
    assert analysis.non_null_provenance_rows == 2
    assert analysis.max_expression_length == len("(r3 AND s1) OR (r4 AND s1)")
    assert analysis.max_variable_count == 3
