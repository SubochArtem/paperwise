from collections.abc import MutableMapping
from typing import Any

import sentry_sdk

from app.shared.config import Settings

SKIPPED_LOG_KEYS = frozenset({"event", "exc_info", "level", "timestamp"})
MAX_LOG_VALUE_LENGTH = 500
SECRET_TERMS = ["password", "secret", "token", "key", "authorization", "cookie", "dsn"]


def init_error_tracking(settings: Settings, component: str) -> None:
    """Sends errors to GlitchTip (Sentry protocol) when SENTRY_DSN is set."""
    if settings.sentry_dsn is None:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.app_env,
        release=settings.sentry_release,
        server_name=component,
        traces_sample_rate=0.0,
        # Documents are customers' business data: keep bodies, LLM payloads and users out.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_bodies": [],
            "http_headers": {"request": {"mode": "denylist", "terms": SECRET_TERMS}},
            "url_query_params": {"mode": "denylist", "terms": SECRET_TERMS},
            "gen_ai": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": {"mode": "denylist", "terms": SECRET_TERMS},
        },
    )
    sentry_sdk.set_tag("component", component)


def report_errors(
    _: Any, method_name: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """structlog processor: error logs become GlitchTip events (structlog bypasses `logging`)."""
    if method_name not in {"error", "exception", "critical"} or not sentry_sdk.is_initialized():
        return event_dict
    exc_info = event_dict.get("exc_info")
    with sentry_sdk.new_scope() as scope:
        scope.set_context("log", _log_context(event_dict))
        if exc_info:
            sentry_sdk.capture_exception(exc_info if exc_info is not True else None)
        else:
            sentry_sdk.capture_message(str(event_dict.get("event")), level="error")
    return event_dict


def _log_context(event_dict: MutableMapping[str, Any]) -> dict[str, str]:
    context = {}
    for key, value in event_dict.items():
        if key in SKIPPED_LOG_KEYS:
            continue
        secret = any(term in key.lower() for term in SECRET_TERMS)
        context[key] = "[Filtered]" if secret else str(value)[:MAX_LOG_VALUE_LENGTH]
    return context
