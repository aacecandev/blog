"""Prometheus metrics for the blog backend.

Metrics are served on their own port (``DEV_BLOG_METRICS_PORT``, 0 disables
them) so the HTTPRoute that publishes ``/api/*`` never exposes them.
"""

from __future__ import annotations

import time

from prometheus_client import Counter, Gauge, Histogram, start_http_server
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from .config import logger

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests by method, route template and status code.",
    ["method", "handler", "status"],
)
HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration by method and route template.",
    ["method", "handler"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
CACHE_LOOKUPS = Counter(
    "blog_cache_lookups_total",
    "Cache lookups by cache and result (hit or miss).",
    ["cache", "result"],
)
S3_ERRORS = Counter(
    "blog_s3_errors_total",
    "Failed S3 operations by operation.",
    ["operation"],
)
POSTS = Gauge("blog_posts", "Posts in the last loaded post list.")


def record_cache_lookup(cache: str, hit: bool) -> None:
    """Count a cache lookup."""
    CACHE_LOOKUPS.labels(cache=cache, result="hit" if hit else "miss").inc()


class MetricsMiddleware(BaseHTTPMiddleware):
    """Count and time every request by its route template (not the raw path)."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            handler = getattr(route, "path", "unmatched")
            HTTP_REQUESTS.labels(method=request.method, handler=handler, status=str(status)).inc()
            HTTP_DURATION.labels(method=request.method, handler=handler).observe(
                time.perf_counter() - start
            )


def start_metrics_server(port: int) -> bool:
    """Serve the metrics on ``port``; 0 disables them.

    Returns:
        True if the metrics server was started.
    """
    if port <= 0:
        logger.info("Prometheus metrics disabled (set DEV_BLOG_METRICS_PORT to enable)")
        return False
    start_http_server(port)
    logger.info("Prometheus metrics on port %d", port)
    return True
