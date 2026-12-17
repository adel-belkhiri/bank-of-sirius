"""Native span events for opentelemetry.sdk.trace, independent of exporters."""

from ctypes import CDLL, c_char_p, c_long, c_uint64
from functools import lru_cache
import os
import threading


@lru_cache(maxsize=1)
def _provider():
    # Gunicorn can import the SDK in its master. Start UST threads on the
    # first recorded span in the worker that actually uses them.
    if os.getenv("SIRIUS_LTTNG_ENABLED", "true").lower() != "true":
        return None
    lib = CDLL("libsirius_python.so")
    lib.sirius_start.argtypes = [c_char_p, c_char_p, c_char_p, c_long]
    lib.sirius_end.argtypes = [c_char_p, c_char_p, c_char_p, c_char_p, c_uint64]
    lib.sirius_start.restype = lib.sirius_end.restype = None
    return lib


def start_span(span):
    lib = _provider()
    if lib and lib.sirius_start_enabled():
        parent = span.parent.span_id if span.parent else 0
        lib.sirius_start(
            b"%032x" % span.context.trace_id,
            b"%016x" % span.context.span_id,
            b"%016x" % parent,
            threading.get_native_id(),
        )


def end_span(span):
    lib = _provider()
    if lib and lib.sirius_end_enabled():
        service = span.resource.attributes.get("service.name", "")
        lib.sirius_end(
            b"%032x" % span.context.trace_id,
            b"%016x" % span.context.span_id,
            str(service).encode("utf-8", "replace"),
            span.name.encode("utf-8", "replace"),
            max(0, span.end_time - span.start_time),
        )
