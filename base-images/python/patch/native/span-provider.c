#define LTTNG_UST_TRACEPOINT_CREATE_PROBES
#define LTTNG_UST_TRACEPOINT_DEFINE
#include "span-events.h"

int sirius_start_enabled(void)
{
    return lttng_ust_tracepoint_enabled(otl_ust_python, start_span);
}

int sirius_end_enabled(void)
{
    return lttng_ust_tracepoint_enabled(otl_ust_python, end_span);
}

void sirius_start(const char *trace, const char *span, const char *parent, long tid)
{
    lttng_ust_tracepoint(otl_ust_python, start_span, trace, span, parent, tid);
}

void sirius_end(const char *trace, const char *span, const char *service, const char *name, uint64_t duration)
{
    lttng_ust_tracepoint(otl_ust_python, end_span, trace, span, service, name, duration);
}
