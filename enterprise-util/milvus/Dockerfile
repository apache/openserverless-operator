# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
#
# Built only into a local OCI archive until the maintainer approves publication.
ARG MILVUS_BASE=docker.io/milvusdb/milvus@sha256:ea3b924dfb2129fa2daca569eab657b4fcebc4baaed5706cf30d51e19d99b0c9
ARG GO_BASE=docker.io/library/golang@sha256:d82c8c8dab5c865232fec0667bc1d1e7796800739ec1cac0c9ba88dd744adeb0
FROM --platform=$TARGETPLATFORM ${MILVUS_BASE} AS upstream
FROM --platform=$BUILDPLATFORM ${GO_BASE} AS go-toolchain
FROM --platform=$BUILDPLATFORM docker.io/library/ubuntu@sha256:9040fa528ca1bf83869d9572c53fa2047335e980ac5606774b369d3363d97591 AS compiler
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY build-inputs.json inputs.json build-inputs.py /recipe/
# Optional CA is supplied as a secret mount, never copied into the runtime image.
RUN --mount=type=secret,id=build_ca,mode=0444 \
    set -eu; ca=(); if test -f /run/secrets/build_ca; then ca=(-o Acquire::https::CaInfo=/run/secrets/build_ca); fi; \
    printf 'deb https://snapshot.ubuntu.com/ubuntu/20261223T000000Z/ jammy main universe\ndeb https://snapshot.ubuntu.com/ubuntu/20261223T000000Z/ jammy-updates main universe\ndeb https://snapshot.ubuntu.com/ubuntu/20261223T000000Z/ jammy-security main universe\n' >/etc/apt/sources.list; \
    apt-get "${ca[@]}" -o APT::Update::Error-Mode=any update; \
    DEBIAN_FRONTEND=noninteractive apt-get "${ca[@]}" -y --no-install-recommends install \
      build-essential pkg-config gcc-aarch64-linux-gnu g++-aarch64-linux-gnu libc6-dev-arm64-cross gcc-x86-64-linux-gnu g++-x86-64-linux-gnu libc6-dev-amd64-cross libjemalloc-dev python3 git ca-certificates; \
    test -z "$(dpkg --audit)"; apt-get check; apt-get clean; rm -rf /var/lib/apt/lists/*
COPY --from=go-toolchain /usr/local/go /usr/local/go
COPY . /recipe/
COPY inputs/ /inputs/
ENV PATH=/usr/local/go/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    GOENV=off GOWORK=off GOTOOLCHAIN=local GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org \
    GOMODCACHE=/modules GOCACHE=/tmp/cache GOMAXPROCS=4
WORKDIR /src
RUN python3 /recipe/build-inputs.py prepare
RUN --mount=type=secret,id=build_ca,mode=0444 \
    set -eu; if test -f /run/secrets/build_ca; then export SSL_CERT_FILE=/run/secrets/build_ca; fi; \
    test "$(go env GOVERSION)" = go1.26.12; go mod download; go mod verify
FROM compiler AS patched-etcd
RUN python3 /recipe/build-inputs.py etcd-overlay
FROM compiler AS executable
COPY --from=upstream / /target/
ARG TARGETARCH
RUN --mount=type=bind,from=patched-etcd,source=/overlay/embed/serve.go,target=/modules/go.etcd.io/etcd/server/v3@v3.6.18/embed/serve.go \
    --mount=type=tmpfs,target=/tmp/build,size=15032385536 \
    bash /recipe/build-source.sh

FROM upstream AS runtime
USER root
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
COPY runtime-${TARGETARCH}.tsv /tmp/runtime.lock
RUN --mount=type=secret,id=build_ca,mode=0444 \
    set -eu; ca=(); if test -f /run/secrets/build_ca; then ca=(-o Acquire::https::CaInfo=/run/secrets/build_ca); fi; \
    printf 'deb https://snapshot.ubuntu.com/ubuntu/20261223T000000Z/ jammy main universe\ndeb https://snapshot.ubuntu.com/ubuntu/20261223T000000Z/ jammy-updates main universe\ndeb https://snapshot.ubuntu.com/ubuntu/20261223T000000Z/ jammy-security main universe\n' >/etc/apt/sources.list; \
    apt-get "${ca[@]}" -o APT::Update::Error-Mode=any update; \
    set --; while IFS=$'\t' read -r package version; do set -- "$@" "$package=$version"; done </tmp/runtime.lock; \
    DEBIAN_FRONTEND=noninteractive apt-get "${ca[@]}" -y --no-install-recommends install "$@"; \
    test -z "$(dpkg --audit)"; apt-get check; \
    dpkg-query -W -f='${Package}\t${Version}\n' | LC_ALL=C sort >/tmp/runtime.actual; \
    diff -u /tmp/runtime.lock /tmp/runtime.actual; \
    apt-get clean; rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/* /var/log/* /tmp/runtime.actual /tmp/runtime.lock
COPY --from=executable /out/milvus /milvus/bin/milvus
COPY --from=executable /out/licenses /usr/share/doc/openserverless-milvus/licenses
FROM scratch AS build-evidence
COPY --from=executable /out/build-info.txt /out/executable.sha256 /out/compiler-packages.tsv /
COPY --from=executable /out/licenses /licenses
COPY --from=runtime /etc/apt/sources.list /runtime-sources.list

# Flatten the updated filesystem so superseded vulnerable binaries are not shipped.
FROM scratch AS image
COPY --from=runtime / /
ENV PATH=/milvus/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    LD_LIBRARY_PATH=/milvus/lib::/usr/lib LD_PRELOAD=:/milvus/lib/libjemalloc.so MALLOC_CONF=background_thread:true
WORKDIR /milvus/
ENTRYPOINT ["/tini", "--"]
LABEL org.opencontainers.image.version="2.5.27-openserverless-security-r2" \
      org.opencontainers.image.source="https://github.com/apache/openserverless-operator" \
      org.opencontainers.image.base.digest="sha256:ea3b924dfb2129fa2daca569eab657b4fcebc4baaed5706cf30d51e19d99b0c9"

