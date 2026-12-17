# Development Guide

This document describes how to develop and add features to the Bank of Sirius application in your local environment.

## Prerequisites

1. A clone of this repository.
2. A linux build environment.

## Install Tools

You can use MacOS or Linux as your dev environment - all these languages and tools support both.

1. [Docker](https://www.docker.com/products/docker-desktop) with Compose v2
2. [GNU Make 4.x](https://www.gnu.org/software/make/)
3. JDK 17 for the Java build. The repository includes a Maven wrapper.
4. OpenSSL for generating development keys
5. GNU patch for the Java SDK build

## Start the local stack

Start the services from the repository root on a Linux development host.

```sh
make DOCKER='sudo docker' compose-up
sudo docker compose ps -a
```

If your user can access Docker directly, use `make compose-up` and omit `sudo` from Docker commands.
The first run creates development keys if both are absent and builds missing database, Java,
Python and NGINX images. It reuses existing images. After editing service code, rebuild the relevant
group with the Make targets below. For subsequent starts, `sudo docker compose up -d` is sufficient.

Open [Bank of Sirius](http://localhost:8080) once the services have initialized.
[Jaeger](http://localhost:16686) shows the traces. The app and databases use host networking
and demo credentials, so use a development host. The project collector receives OTLP on
loopback ports 9978 and 9979 and can run alongside a host collector on 4317 and 4318.

The local NGINX image links the OpenTelemetry C++ SDK and exports spans over OTLP.
To replace existing images after updating any SDK patches, run both commands.

```sh
make DOCKER='sudo docker' docker-instrumented-images
sudo docker compose up -d
```

Use `sudo docker compose stop` to stop the stack while keeping its containers and data.

## Makefile Targets

The following code block shows the valid targets for the make process. Most of these options are self-explanatory, but
to completely build the application one can run `make docker-all-images`. To push the new versions to the defined
registry, you can run `make release`. Note that this assumes you have the appropriate permissions to push to the defined
registry.

```
checkstyle                   Run all code style checks
clean                        Cleanup everything
compose-up                   Build missing local service images and start the development stack
docker-all-images            Build all container images
docker-base-images           Build base images inherited by other images
docker-db-images             Build database container images
docker-java-images           Build Java container images
docker-nginx-images          Build NGINX with the patched OpenTelemetry C++ SDK
docker-instrumented-images   Rebuild all seven services that create spans
docker-python-images         Build Python container images
java-build                   Builds all Java applications
java-checkstyle              Java code style check
java-test                    Runs unit tests for all Java applications
java-test-coverage           Creates test coverage reports for all Java applications
java-test-coverage-summary   Shows a summary of the test coverage reports for all Java applications
python-checkstyle            Python code style check
python-preproc-requirements  Run pip-compile for all requirements.in files
python-test                  Runs unit tests for all Python applications
python-test-coverage         Creates test coverage reports for all Python applications
release                      Release container images to registry
test                         Run all automated tests
update-manifests             Updates Kubernetes manifest files to use the current deployment version
version                      Outputs the current version
version-update               Prompts for a new version
```

## Adding External Packages

### Python

If you're adding a new feature that requires a new external Python package in one or more services (`frontend`
, `contacts`, `userservice`), you must regenerate the `requirements.txt` file using `piptools`. This is what the Python
Dockerfiles use to install external packages inside the containers.

To add a package:

1. Add the package name to `requirements.in` within the `src/<service>` directory:

2. Then run the make target `python-preproc-requirements`. This will transform all Python projects' `requirements.in`
   files to `requirements.txt` if there have been changes to the `requirements.in` file.

3. Re-run `make` with the appropriate target for your build. To build just the python packages you can
   run `make docker-python-images`

### Java

If you're adding a new feature to one or more of the Java services (`ledgerwriter`, `transactionhistory`
, `balancereader`) and require a new third-party package, do the following:

1. Add the package to the `pom.xml` file in the `src/<service>` directory, under `<dependencies>`. You can find specific
   package info
   in [Maven Central](https://search.maven.org/) ([example](https://search.maven.org/artifact/org.postgresql/postgresql/42.2.16.jre7/jar))
   . Example:

```
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
        </dependency>
```

3. Re-run `make` with the appropriate target for your build. To build just the java packages you can
   run `make docker-java-images`

## Capture SDK spans with LTTng 2.15

On a Linux host with LTTng-tools 2.15 and Babeltrace 2, start the system session
daemon before the containers. Compose mounts its `/var/run/lttng` directory.
Creating a root recording session starts the daemon if needed.

| Service | Instrumented OpenTelemetry SDK | Userspace event pattern |
|---|---|---|
| NGINX | [C++ 1.6.0](../src/nginx/patch/lttng-instrumentation.patch) | `opentelemetry_ust:*` |
| Frontend, contacts, user service | [Python 1.11.1](../base-images/python/patch/lttng-instrumentation.patch) | `otl_ust_python:*` |
| Balance reader, ledger writer, transaction history | [Java 1.22.0](java-lttng-instrumentation.md) | `otl_ust_java:*` |

Each SDK emits `start_span` and `end_span` from its recording span implementation.
NGINX and Java use Ubuntu's APT packages for UST 2.15. The NGINX image preloads
`liblttng-ust-fork.so.1` to register the worker processes. Python's Debian Bullseye
base provides UST 2.12, so its [SDK image](../base-images/python/Dockerfile.sdk)
builds UST 2.15.1 against the same libc as the Gunicorn workers.
The two PostgreSQL containers have no OpenTelemetry SDK. The client SDKs capture
database calls where client instrumentation is enabled.

```sh
session="sirius-$(date +%s)"
sudo lttng create "$session" --output="/tmp/$session"
sudo lttng enable-event --session="$session" --userspace 'opentelemetry_ust:*,otl_ust_python:*,otl_ust_java:*'
make DOCKER='sudo docker' compose-up
# Wait for the application to start before sending traffic.
sudo lttng start "$session"
curl -fsS http://127.0.0.1:8080/z/health
sudo lttng stop "$session"
sudo lttng destroy "$session"
sudo babeltrace2 "/tmp/$session" | grep 'opentelemetry_ust:'
```

For a session named `test` that already enables Java, add the other providers with
`sudo lttng enable-event --session=test --userspace 'opentelemetry_ust:*,otl_ust_python:*'`.
Check the rules with `sudo lttng list test`. The command `sudo lttng list -u` shows
registered providers regardless of the recording rules. Python workers register on
their first recorded span. Use port 8080 to go through NGINX. Port 8060 goes directly
to the frontend.

Match events by trace ID and span ID. The C++ fields `trace_id_high` and
`trace_id_low` each represent 16 hexadecimal digits. Concatenate them in that order.
The Java and Python events already carry hexadecimal strings.

For an end-to-end check on the running demo, install the Babeltrace 2 Python
bindings (`python3-bt2`) and run the following command.

```sh
sudo /usr/bin/python3 -I build/bin/verify_instrumentation.py
```

This creates a separate temporary session, exercises the seeded login, dashboard
and HTTP endpoints, and compares the recorded pairs with Jaeger on port 16686.
It leaves the trace in the printed directory for inspection.

## Continuous Integration

Github actions are used for continuous integration (CI) for this project. Due to time constrains we have been unable to
reimplement the UI tests and deployment tests in the fork.
