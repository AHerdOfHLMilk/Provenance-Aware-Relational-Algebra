"""Unit tests for the probabilistic middleware path using a fake executor."""

from provenance_ra.middleware import ProvenanceMiddleware


class FakeExecutor:
    """Simple stub that mimics the PostgreSQL executor API used by the middleware."""

    def __init__(self) -> None:
        self.queries: list[str] = []
        self.probability_requests: list[list[str]] = []

    def fetch_all(self, sql: str):
        self.queries.append(sql)
        return [
            {
                "a": 1,
                "c": 10,
                "_prov": "(r1 AND s1) OR (r2 AND s1)",
            }
        ]

    def fetch_event_probabilities(self, event_names, *, schema: str = "public"):
        del schema
        requested = sorted(event_names)
        self.probability_requests.append(requested)
        return {"r1": 0.4, "r2": 0.6, "s1": 0.9}


class IncompleteProbabilityExecutor(FakeExecutor):
    """Executor stub that omits one required event probability."""

    def fetch_event_probabilities(self, event_names, *, schema: str = "public"):
        del schema
        requested = sorted(event_names)
        self.probability_requests.append(requested)
        return {"r1": 0.4}


def test_run_probabilistic_query_returns_probability_and_analysis() -> None:
    executor = FakeExecutor()
    middleware = ProvenanceMiddleware(executor)

    result = middleware.run_probabilistic_query(
        "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b"
    )

    assert "JOIN ra_s AS s ON r.b = s.b" in result.rewritten_sql
    assert round(result.rows[0]["_prob"], 6) == 0.684
    assert result.event_probabilities == {"r1": 0.4, "r2": 0.6, "s1": 0.9}
    assert result.lineage_analysis["row_count"] == 1
    assert result.probability_analysis["avg_probability"] == 0.684
    assert executor.probability_requests == [["r1", "r2", "s1"]]


def test_run_probabilistic_query_uses_explicit_probability_overrides() -> None:
    executor = FakeExecutor()
    middleware = ProvenanceMiddleware(executor)

    result = middleware.run_probabilistic_query(
        "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b",
        event_probabilities={"r1": 0.1, "r2": 0.2, "s1": 0.5},
    )

    assert round(result.rows[0]["_prob"], 6) == 0.14
    assert executor.probability_requests == []


def test_run_probabilistic_query_raises_when_executor_omits_required_event_probability() -> None:
    executor = IncompleteProbabilityExecutor()
    middleware = ProvenanceMiddleware(executor)

    try:
        middleware.run_probabilistic_query(
            "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b"
        )
    except KeyError as error:
        message = str(error)
        assert "Missing probability" in message
        assert "r2" in message or "s1" in message
    else:
        raise AssertionError("Expected KeyError when the executor omits a required event probability")
