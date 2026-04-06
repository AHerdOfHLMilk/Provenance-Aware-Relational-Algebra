"""Unit tests for probabilistic evaluation utilities."""

from provenance_ra import (
    analyze_probability_rows,
    annotate_rows_with_probability,
    collect_row_event_variables,
    evaluate_probability_text,
    provenance_text_to_formula,
)


def test_provenance_text_to_formula_converts_cnf_like_text() -> None:
    formula = provenance_text_to_formula("s1 AND (r1 OR r2)")
    assert str(formula) in {"(r1 & s1) | (r2 & s1)", "(r2 & s1) | (r1 & s1)"}


def test_evaluate_probability_text_computes_exact_probability() -> None:
    probability = evaluate_probability_text(
        "(r1 AND s1) OR (r2 AND s1)",
        {"r1": 0.4, "r2": 0.6, "s1": 0.9},
    )

    assert round(probability, 6) == 0.684


def test_evaluate_probability_text_accepts_simplified_boolean_constants() -> None:
    assert evaluate_probability_text("1", {}) == 1.0
    assert evaluate_probability_text("0", {}) == 0.0


def test_collect_row_event_variables_discovers_events_across_rows() -> None:
    events = collect_row_event_variables(
        [
            {"_prov": "r1 OR r2"},
            {"_prov": "(r3 AND s1)"},
        ]
    )
    assert events == ["r1", "r2", "r3", "s1"]


def test_annotate_rows_with_probability_adds_prob_column() -> None:
    rows = annotate_rows_with_probability(
        [{"a": 1, "_prov": "r1 OR r2"}],
        {"r1": 0.4, "r2": 0.6},
    )

    assert round(rows[0]["_prob"], 6) == 0.76


def test_analyze_probability_rows_reports_summary_statistics() -> None:
    analysis = analyze_probability_rows(
        [
            {"_prob": 0.25},
            {"_prob": 0.75},
        ]
    )

    assert analysis.row_count == 2
    assert analysis.avg_probability == 0.5
    assert analysis.min_probability == 0.25
    assert analysis.max_probability == 0.75


def test_evaluate_probability_text_raises_on_missing_event_probability() -> None:
    try:
        evaluate_probability_text("r1 AND s1", {"r1": 0.4})
    except KeyError as error:
        assert "s1" in str(error)
    else:
        raise AssertionError("Expected KeyError for missing event probability")
