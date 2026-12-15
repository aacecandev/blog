"""Tests for the Prometheus metrics (REQ-144 of the homelab)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from prometheus_client import REGISTRY


def _value(name: str, labels: dict[str, str]) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


def test_requests_counted_by_route_template(test_client: TestClient) -> None:
    labels = {"method": "GET", "handler": "/health", "status": "200"}
    before = _value("http_requests_total", labels)
    assert test_client.get("/health").status_code == 200
    assert _value("http_requests_total", labels) == before + 1
    assert (
        _value("http_request_duration_seconds_count", {"method": "GET", "handler": "/health"}) > 0
    )


def test_unknown_paths_do_not_create_handler_labels(test_client: TestClient) -> None:
    labels = {"method": "GET", "handler": "unmatched", "status": "404"}
    before = _value("http_requests_total", labels)
    test_client.get("/does-not-exist-12345")
    assert _value("http_requests_total", labels) == before + 1


def test_metrics_not_served_by_the_app(test_client: TestClient) -> None:
    assert test_client.get("/metrics").status_code == 404


def test_cache_lookups_counted() -> None:
    from ..cache import clear_all_caches, get_post_cached, set_post_cached

    clear_all_caches()
    miss = {"cache": "post", "result": "miss"}
    hit = {"cache": "post", "result": "hit"}
    misses, hits = _value("blog_cache_lookups_total", miss), _value("blog_cache_lookups_total", hit)
    assert get_post_cached("metrics-test") is None
    set_post_cached("metrics-test", {"slug": "metrics-test"})
    assert get_post_cached("metrics-test") is not None
    assert _value("blog_cache_lookups_total", miss) == misses + 1
    assert _value("blog_cache_lookups_total", hit) == hits + 1
    clear_all_caches()


def test_s3_errors_counted() -> None:
    from ..s3_client import S3Error

    before = _value("blog_s3_errors_total", {"operation": "get"})
    S3Error("boom", operation="get")
    assert _value("blog_s3_errors_total", {"operation": "get"}) == before + 1


def test_metrics_server_disabled_by_default() -> None:
    from ..metrics import start_metrics_server

    assert start_metrics_server(0) is False
