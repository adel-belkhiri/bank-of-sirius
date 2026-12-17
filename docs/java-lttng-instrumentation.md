# Reproducing Java span tracing with LTTng 2.15

Use these steps to rebuild Balance Reader, Ledger Writer and Transaction History,
then match each SDK span's native start and end events on the Linux Docker host.

The verified combination was **LTTng-tools 2.15.0 on the host**, **LTTng-UST 2.15.1 in the images**, **OpenJDK 17**, and **OpenTelemetry SDK 1.22.0**. No changes to the service controllers or Java logging configuration were needed.

## How the Java SDK is wired

The repository includes an older copy of the OpenTelemetry 1.22.0 source JAR
under `repo/` with Java logging hooks. The [SDK patch](../base-images/java/patch/lttng-instrumentation.patch)
replaces those calls in `SdkSpan` with JNI calls. You do not need to install a JUL
agent JAR in Maven or run Maven as root.

1. Maven builds the application normally using the upstream SDK dependency.
2. [The packaging script](../build/bin/instrument-java-sdk.sh) extracts `SdkSpan.java`
   from the checked-in source JAR, applies the patch and compiles it against the
   libraries in each Spring Boot application. It replaces the class inside the
   nested SDK JAR in `target/lttng/<service>.jar`. The original Maven artifact stays intact.
3. The [Java base image](../base-images/java/Dockerfile) installs LTTng-UST 2.15
   with APT and builds [the JNI library](../base-images/java/native/span-provider.cpp).
   The service images copy the instrumented JARs. The image sets `SIRIUS_LTTNG_ENABLED=true`.
4. `SdkSpan` emits events directly through [the native provider](../base-images/java/native/span-events.h).
   Sleuth keeps its normal span processors and OTLP exporter.

### Event contract

| Event | String fields | How to use it |
|---|---|---|
| `otl_ust_java:start_span` | `trace_id`, `span_id`, `parent_span_id` | Group work by trace and reconstruct parent/child relationships. A root span has an all-zero parent span ID. |
| `otl_ust_java:end_span` | `trace_id`, `span_id`, `service_name`, `op_name` | Identify the service and operation. Use both IDs to find the start event and subtract its timestamp from the end timestamp. |

Only recording spans emit events. Pair them by ID because spans on different
threads and services can overlap. Starting or stopping a session during a request
can leave an unmatched event.

## 1. Hand off the right files

Copy the checkout including the SDK source JAR in `repo/`, the patch, the JNI
sources, the build script, the Make rules, and the Docker and Compose files.

You do **not** need to share `target/`, your Maven cache, the old experimental `base-images/java/libs/` directory, or a private JWT key. If the receiving machine has previously installed a patched SDK under the upstream Maven coordinates, use an empty Maven local repository for the build below.

## 2. Build the Java services and their database

Run the commands from the repository root on a Linux host with Docker Engine, Compose v2, GNU Make, GNU patch, JDK 17, OpenSSL, LTTng-tools 2.15.x, and Babeltrace 2. The first build needs access to Maven Central, container image registries, and the Ubuntu package archive. Use a development host because this checkout uses host networking and demo credentials.

```sh
./mvnw -version                # Check that Maven is using Java 17.
sudo docker compose version
sudo lttng --version          # Check the binary that will control the host session.
babeltrace2 --version
sudo docker compose config -q
```

1. **Check the JDK.** Select JDK 17 with `JAVA_HOME` if needed.

2. **Build the SDK and local images.** Run these commands as your normal user.

   ```sh
   make DOCKER='sudo docker' docker-java-images docker-image-build/src/ledger-db
   sudo docker run --rm --network none bos-java sh -ec \
     'pkg-config --modversion lttng-ust; ldd /usr/local/lib/jni/libsirius_span_tracepoints.so'
   ```

   Expect version 2.15.x and a path for every dependency.

3. **Set up development keys.** Generate a new pair locally if both key files are absent.

   ```sh
   (cd jwt_keys && test ! -e jwtRS256.key && test ! -e jwtRS256.key.pub && sh generate_dev_secret.sh)
   ```

   If you already have keys, skip generation and check that `jwt_keys/jwtRS256.key.pub` is readable. The [key generator](../jwt_keys/generate_dev_secret.sh) writes to its current directory and can overwrite existing keys.

## 3. Record and verify a live trace

Use the same shell for these commands so the session variables survive. Create the host session **before** starting the Java containers. Compose mounts `/var/run/lttng` into them so the native UST libraries can reach the host session daemon. The containers do not need their own daemon.

```sh
session="sirius-java-$(date +%Y%m%d-%H%M%S)"
trace_dir="/tmp/$session"
sudo lttng create "$session" --output="$trace_dir"
sudo lttng enable-event --session="$session" --userspace 'otl_ust_java:*'
sudo lttng start "$session"

sudo docker compose up -d balance-reader ledger-writer transaction-history
sudo docker compose ps -a
```

Compose also starts the ledger database and telemetry dependencies. Once Spring has initialized, confirm the host sees both tracepoints, then send requests to each service. The health checks use the host ports from this checkout. The deliberately unmapped `/trace-smoke` request exercises HTTP tracing without needing credentials or modifying a bank account; **404 is expected** for that request.

```sh
sudo lttng list --userspace | grep 'otl_ust_java:'
for port in 8010 8020 8030; do
  curl -fsS -o /dev/null -w "$port health: %{http_code}\n" "http://localhost:$port/z/health"
  curl -sS -o /dev/null -w "$port smoke:  %{http_code}\n" "http://localhost:$port/trace-smoke"
done

sudo lttng stop "$session"
sudo lttng destroy "$session"
sudo babeltrace2 "$trace_dir" | grep 'otl_ust_java:' > "$trace_dir.events"
grep -m 1 'otl_ust_java:start_span' "$trace_dir.events"
for service in balance-reader ledger-writer transaction-history; do
  grep -m 1 "service_name = \"$service\"" "$trace_dir.events"
done
```

All three health checks should return HTTP 200. Match start and end events by
trace ID and span ID. The [full stack check](development.md#capture-sdk-spans-with-lttng-215)
also compares these pairs with the OTLP exports in Jaeger.

## If it doesn't work

| Symptom | What to check |
|---|---|
| `pull access denied for bos-…` | Build the local image named in the error. Compose service `balance-reader`, for example, uses image `bos-balancereader`, without the extra hyphen. |
| `UnsatisfiedLinkError: no sirius_span_tracepoints in java.library.path` | Check `ldd` using the image command above. Verify the **service** was rebuilt on the new base and that neither its JVM command nor a deployment override replaces the base image's library path. |
| Service is healthy but no provider appears | Check both `ENABLE_TRACING=true` (Sleuth) and `SIRIUS_LTTNG_ENABLED=true` (the SDK hooks). The Java image sets the latter explicitly. Verify the Compose socket mount, the host's session daemon, matching 2.15.x versions, and that you are listing **userspace** events on the Docker host. |
| Provider appears but the trace is empty | Registration alone does not enable a recording rule. Enable the quoted `'otl_ust_java:*'` pattern, start the session, generate work while it is active, then stop it and read the correct output directory. |
| `/z/health` fails or the JVM exits | Run `sudo docker compose logs --tail=100 ledger-db balance-reader ledger-writer transaction-history`. Check database readiness, the public-key mount, and required Compose variables. In a manual run, Ledger Writer also needs `ENABLE_METRICS`. A collector export error alone is not proof that native recording failed. |
| Want OTLP but not LTTng | Set `SIRIUS_LTTNG_ENABLED=false` in the Java service's container environment and recreate it. Leave `ENABLE_TRACING=true` and the OTLP endpoint configured. No Java logger settings need to change. |
