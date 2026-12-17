#undef LTTNG_UST_TRACEPOINT_PROVIDER
#define LTTNG_UST_TRACEPOINT_PROVIDER otl_ust_python
#undef LTTNG_UST_TRACEPOINT_INCLUDE
#define LTTNG_UST_TRACEPOINT_INCLUDE "./span-events.h"

#if !defined(SIRIUS_PYTHON_EVENTS_H) || defined(LTTNG_UST_TRACEPOINT_HEADER_MULTI_READ)
#define SIRIUS_PYTHON_EVENTS_H
#include <lttng/tracepoint.h>
#include <stdint.h>

LTTNG_UST_TRACEPOINT_EVENT(otl_ust_python, start_span,
    LTTNG_UST_TP_ARGS(const char *, trace, const char *, span, const char *, parent, long, tid),
    LTTNG_UST_TP_FIELDS(lttng_ust_field_string(trace_id, trace)
                        lttng_ust_field_string(span_id, span)
                        lttng_ust_field_string(parent_span_id, parent)
                        lttng_ust_field_integer(long, tid, tid)))

LTTNG_UST_TRACEPOINT_EVENT(otl_ust_python, end_span,
    LTTNG_UST_TP_ARGS(const char *, trace, const char *, span, const char *, service,
                      const char *, name, uint64_t, duration),
    LTTNG_UST_TP_FIELDS(lttng_ust_field_string(trace_id, trace)
                        lttng_ust_field_string(span_id, span)
                        lttng_ust_field_string(service_name, service)
                        lttng_ust_field_string(op_name, name)
                        lttng_ust_field_integer(uint64_t, duration_ns, duration)))
#endif

#include <lttng/tracepoint-event.h>
