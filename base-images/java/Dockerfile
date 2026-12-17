# Copyright 2021 F5
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

FROM ubuntu:26.10

LABEL org.opencontainers.image.source=https://github.com/nginxinc/bank-of-sirius

ENV LANG=C.UTF-8 \
    PORT=8080 \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    JAVA_TOOL_OPTIONS="-Djava.security.egd=file:/dev/urandom -XX:MaxRAMPercentage=50 -Djava.library.path=/usr/local/lib/jni" \
    SIRIUS_LTTNG_ENABLED=true

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates g++ liblttng-ust-dev=2.15.* openjdk-17-jdk-headless pkg-config && \
    rm -rf /var/lib/apt/lists/*

COPY native/ /tmp/span-provider/
RUN set -eu; \
    java_home="$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")"; \
    mkdir -p /usr/local/lib/jni; \
    g++ -shared -fPIC -O2 -I/tmp/span-provider -I"$java_home/include" -I"$java_home/include/linux" \
        /tmp/span-provider/span-provider.cpp -o /usr/local/lib/jni/libsirius_span_tracepoints.so \
        $(pkg-config --cflags --libs lttng-ust); \
    mkdir -p /app/libs /app/resources /app/classes; \
    groupadd --gid 1919 app; useradd --home-dir /app --uid 1919 --gid app app; chown app:app /app

COPY app/log4j2.xml /app/log4j2.xml
EXPOSE 8080
WORKDIR /app
CMD []
