#undef LTTNG_UST_TRACEPOINT_PROVIDER
#define LTTNG_UST_TRACEPOINT_PROVIDER otl_ust_java
#undef LTTNG_UST_TRACEPOINT_INCLUDE
#define LTTNG_UST_TRACEPOINT_INCLUDE "./span-events.h"

#if !defined(SIRIUS_SPAN_EVENTS_H) || defined(LTTNG_UST_TRACEPOINT_HEADER_MULTI_READ)
#define SIRIUS_SPAN_EVENTS_H
#include <lttng/tracepoint.h>

LTTNG_UST_TRACEPOINT_EVENT(otl_ust_java, start_span,
    LTTNG_UST_TP_ARGS(const char *, trace_id, const char *, span_id, const char *, parent_span_id),
    LTTNG_UST_TP_FIELDS(lttng_ust_field_string(trace_id, trace_id)
                        lttng_ust_field_string(span_id, span_id)
                        lttng_ust_field_string(parent_span_id, parent_span_id)))

LTTNG_UST_TRACEPOINT_EVENT(otl_ust_java, end_span,
    LTTNG_UST_TP_ARGS(const char *, trace_id, const char *, span_id, const char *, service_name, const char *, op_name),
    LTTNG_UST_TP_FIELDS(lttng_ust_field_string(trace_id, trace_id)
                        lttng_ust_field_string(span_id, span_id)
                        lttng_ust_field_string(service_name, service_name)
                        lttng_ust_field_string(op_name, op_name)))
#endif

#include <lttng/tracepoint-event.h>
