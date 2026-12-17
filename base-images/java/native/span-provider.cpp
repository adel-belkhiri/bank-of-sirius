#include <jni.h>
#define LTTNG_UST_TRACEPOINT_CREATE_PROBES
#define LTTNG_UST_TRACEPOINT_DEFINE
#include "span-events.h"

namespace {
class UtfChars {
    JNIEnv *env;
    jstring source;
public:
    const char *const value;
    UtfChars(JNIEnv *env, jstring source) : env(env), source(source),
        value(env->ExceptionCheck() ? nullptr : env->GetStringUTFChars(source, nullptr)) {}
    ~UtfChars() { if (value) env->ReleaseStringUTFChars(source, value); }
    UtfChars(const UtfChars &) = delete;
};
}

extern "C" JNIEXPORT void JNICALL
Java_io_opentelemetry_sdk_trace_SdkSpan_traceSpanStart(
        JNIEnv *env, jclass, jstring traceId, jstring spanId, jstring parentSpanId) {
    if (!lttng_ust_tracepoint_enabled(otl_ust_java, start_span)) return;
    UtfChars trace(env, traceId), span(env, spanId), parent(env, parentSpanId);
    if (parent.value) lttng_ust_tracepoint(otl_ust_java, start_span, trace.value, span.value, parent.value);
}

extern "C" JNIEXPORT void JNICALL
Java_io_opentelemetry_sdk_trace_SdkSpan_traceSpanEnd(
        JNIEnv *env, jclass, jstring traceId, jstring spanId, jstring serviceName, jstring opName) {
    if (!lttng_ust_tracepoint_enabled(otl_ust_java, end_span)) return;
    UtfChars trace(env, traceId), span(env, spanId), service(env, serviceName), op(env, opName);
    if (op.value) lttng_ust_tracepoint(otl_ust_java, end_span, trace.value, span.value, service.value, op.value);
}
