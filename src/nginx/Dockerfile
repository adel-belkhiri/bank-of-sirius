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

# The dynamic module must match the exact NGINX version of the runtime.
ARG NGINX_VERSION=1.30.9
FROM bos-java AS builder
ARG NGINX_VERSION
# Reuse the Ubuntu toolchain. UST must match the session daemon on the host.
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      cmake curl make patch libpcre2-dev zlib1g-dev liblttng-ust-dev=2.15.* \
      libabsl-dev libcurl4-openssl-dev libgrpc++-dev libprotobuf-dev protobuf-compiler-grpc protobuf-compiler && \
    rm -rf /var/lib/apt/lists/*
WORKDIR /tmp
RUN curl -fsSL --retry 3 "https://nginx.org/download/nginx-${NGINX_VERSION}.tar.gz" -o nginx.tar.gz && \
    echo "ac9d2bdee6da1f98e12eedf25775048dab2ca2253a4979f54f0402eaaf414039  nginx.tar.gz" | sha256sum -c - && \
    tar xzf nginx.tar.gz && mv "nginx-${NGINX_VERSION}" nginx
RUN curl -fsSL --retry 3 https://codeload.github.com/open-telemetry/opentelemetry-cpp/tar.gz/refs/tags/v1.6.0 -o sdk.tar.gz && \
    echo "802cf9132ee847bd1c72b72bd8116055fd7e78f60a44bb9c10225b41f5e35bff  sdk.tar.gz" | sha256sum -c - && \
    mkdir sdk && tar xzf sdk.tar.gz --strip-components=1 -C sdk && \
    curl -fsSL --retry 3 https://codeload.github.com/open-telemetry/opentelemetry-proto/tar.gz/refs/tags/v0.17.0 -o proto.tar.gz && \
    echo "f269fbcb30e17b03caa1decd231ce826e59d7651c0f71c3b28eb5140b4bb5412  proto.tar.gz" | sha256sum -c - && \
    tar xzf proto.tar.gz --strip-components=1 -C sdk/third_party/opentelemetry-proto && \
    sed -i 's|opentelemetry-proto/.git|opentelemetry-proto/opentelemetry|' sdk/cmake/opentelemetry-proto.cmake
# Both binaries use the very same NGINX headers and feature flags.
RUN cd nginx && ./configure --with-compat --prefix=/etc/nginx --sbin-path=/usr/sbin/nginx \
    --conf-path=/etc/nginx/nginx.conf --pid-path=/tmp/nginx.pid --error-log-path=/dev/stderr --http-log-path=/dev/stdout && \
    make -j2 && make install
COPY patch/lttng-instrumentation.patch /tmp/
RUN cd sdk && patch --fuzz=0 -p1 < ../lttng-instrumentation.patch && \
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG" -DCMAKE_CXX_STANDARD=17 \
      -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
      -DBUILD_TESTING=OFF -DWITH_EXAMPLES=OFF -DWITH_ABSEIL=ON \
      -DWITH_OTLP=ON -DWITH_OTLP_GRPC=ON -DWITH_OTLP_HTTP=OFF && \
    cmake --build build -j2 && cmake --install build
RUN curl -fsSL --retry 3 https://codeload.github.com/open-telemetry/opentelemetry-cpp-contrib/tar.gz/1ec94c82095bab61f06c7393b6f3272469d285af -o contrib.tar.gz && \
    echo "3641ba87cabd15ad5c5740d0c6691af985feea1845eb84bf56d32479a890282a  contrib.tar.gz" | sha256sum -c - && \
    tar xzf contrib.tar.gz && cd opentelemetry-cpp-contrib-*/instrumentation/nginx && \
    sed -i 's|URL "http://nginx.org/download/.*|URL "/tmp/nginx.tar.gz"|' nginx.cmake && \
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG" -DCMAKE_CXX_STANDARD=17 -DCMAKE_POLICY_VERSION_MINIMUM=3.5 && \
    cmake --build build -j2 && cmake --install build

# Resolve the distro-specific gRPC ABI from the binary we just built.
RUN dpkg-query -W -f='${Depends}\n' libgrpc++-dev | tr ',' '\n' | \
    awk '$1 ~ /^libgrpc\+\+[0-9]/ { print $1 }' >/tmp/grpc-runtime && test -s /tmp/grpc-runtime

FROM ubuntu:26.10
COPY --from=builder /tmp/grpc-runtime /tmp/grpc-runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
      liblttng-ust1t64=2.15.* libpcre2-8-0 zlib1g $(cat /tmp/grpc-runtime) && \
    rm -rf /var/lib/apt/lists/*
COPY --from=builder /usr/sbin/nginx /usr/sbin/nginx
COPY --from=builder /usr/local/otel_ngx_module.so /usr/local/
COPY --from=builder /etc/nginx/mime.types /etc/nginx/
COPY etc/nginx/ /etc/nginx/
# The master loads the SDK before forking. Reconnect each worker to sessiond.
ENV LD_PRELOAD=liblttng-ust-fork.so.1
RUN nginx -t
CMD ["nginx", "-g", "daemon off;"]
