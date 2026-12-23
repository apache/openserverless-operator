<!--
Licensed to the Apache Software Foundation (ASF) under one
or more contributor license agreements.  See the NOTICE file
distributed with this work for additional information
regarding copyright ownership.  The ASF licenses this file
to you under the Apache License, Version 2.0 (the
"License"); you may not use this file except in compliance
with the License.  You may obtain a copy of the License at
  http://www.apache.org/licenses/LICENSE-2.0
Unless required by applicable law or agreed to in writing,
software distributed under the License is distributed on an
"AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
KIND, either express or implied.  See the License for the
specific language governing permissions and limitations
under the License.
-->
# Milvus 2.5.27 security backport for OpenServerless 0.9.0

This contribution carries the source changes used for a multiarchitecture LAB
candidate. It is a draft contribution, not an available Apache image or an
approved release. The deployed defaults remain unchanged until image publication
and immutable digest verification are complete.

## Source changes

`source.patch` updates the root and child-module dependency graph, including
embedded etcd 3.6.18 and grpc-gateway/v2 2.35.0, and adapts an etcd configuration
field. The shipped executable no longer includes grpc-gateway v1. Go 1.26.12
was used for the candidate. Milvus remains 2.5.27; native libraries were retained
from each original architecture-specific image.

`embedded-etcd.patch` disables HTTP method override on the embedded etcd gateway.
This is a separate, explicit build overlay over the verified module source:
**do not silently modify the Go module cache**. The external etcd service remains
3.5.17 and is not upgraded by this change. `test-compatibility.patch` contains
additional test-only field migrations and child-module checksums; it was used
for the focused upstream etcd utility package test, not the delivered image.

## Prepare the exact reviewed sources

Requires Python 3.12+ and Git. Download the pinned upstream Milvus archive and
obtain the unmodified `embed/serve.go` from the Go checksum-verified etcd
`server/v3@v3.6.18` module. Preparation is offline and creates a new directory:

```sh
python3 enterprise-util/milvus/prepare.py \
  --archive /path/to/milvus-v2.5.27.tar.gz \
  --etcd-serve /path/to/server/v3@v3.6.18/embed/serve.go \
  --output /path/to/new-build-workspace
```

All archive, patch, original module-file and prepared-file checksums are in
`inputs.json`. Incorrect input or an existing output directory fails closed.
The output contains the patched Milvus tree and `etcd-overlay/embed/serve.go`.
Mount that one file read-only over the corresponding module file in an isolated
build environment. Keep the checksum-verified module cache otherwise unchanged.

## Build a local multiarchitecture image

Requires Python 3.12+, Git and an existing Docker Buildx builder with Linux
AMD64/ARM64 execution support (native workers or BuildKit's QEMU support).
The build compiles both Go executables and uses the upstream native libraries
for each target architecture. The package-manager runs for ARM64 can be emulated;
that is build execution, not native runtime qualification.

Use a new directory on the build data disk. At least 25 GiB free is required;
40 GiB is recommended. Use a copy-on-write BuildKit snapshotter and allow enough
RAM for the bounded 14 GiB temporary linker filesystem per concurrent compile
(32 GiB or more is recommended for the builder). Check the builder's cache disk
separately when it is on another filesystem or remote host.

```sh
python3 enterprise-util/milvus/build.py --output /data/builds/milvus-r2
```

Or, from this directory, `task build OUTPUT=/data/builds/milvus-r2`. The command
uses an existing builder; it does not create infrastructure, push an image or
change a deployment. `--builder NAME` selects an existing Buildx builder.
An optional public CA bundle can be supplied with `--ca-file /path/to/ca-bundle`.
It is mounted for build-time HTTPS and is not copied into the runtime filesystem.
Normal TLS and Ubuntu archive signature checks remain enabled.

A LAB with the standalone BuildKit client can use the same entry point:

```sh
python3 enterprise-util/milvus/build.py \
  --backend buildctl --address unix:///path/to/existing/buildkit.sock \
  --output /data/builds/milvus-r2
```

The command retains `build.log`, `build-process.json`, recipe checksums, build
metadata, the OCI archive and `image-inventory.json`. It stops below 10 GiB free
on the output filesystem, retaining the original log/output for diagnosis.
On failure inspect the log and resolve the reported prerequisite before using
a fresh output directory; no retry or cache pruning is performed automatically.
Temporary compilation files are memory-backed. Build caches and artifacts stay
on the selected build storage; recovery custody is not part of cache cleanup.

`build-inputs.json` pins the upstream image index, Go 1.26.12 image, source/header
archives, Ubuntu signed snapshot and the full runtime package inventories in
`runtime-amd64.tsv` and `runtime-arm64.tsv`. Package versions are checked after
installation; unavailable versions or a mismatched package set fail the build.
The embedded etcd source change is mounted explicitly read-only over the verified
module source during compilation. Go modules are downloaded/verified before the
offline compile; the shared module cache is not patched.

The runtime filesystem is flattened after OS updates and executable replacement,
so superseded executable copies are not shipped in lower layers. Upstream
entrypoint, environment and working-directory contracts are checked. BuildKit
provenance is retained for both runtime manifests, and every OCI blob is verified
before the result is marked **built, not qualified**. Metadata corruption, wrong
architecture, missing provenance, unreferenced blobs and unflattened runtime
layers are covered by `task test` and the PR's regression step.

The build collects license/notice files for the exact compiled Go modules and
source inputs under `/usr/share/doc/openserverless-milvus/licenses`. Two pinned
module-specific declarations are explicit in `build-inputs.json`: overflow's MIT
text is in its module README; milvus-proto declares Apache 2.0 in the upstream
README at the module's exact commit, retained alongside the Apache license text.
This inventory supports Apache's license/notice review; it does not replace it.

## Exact-artifact qualification

The new build is `2.5.27-openserverless-security-r2`. Its digests differ from the
historical `2.5.27-security-lab1` images below. A fresh rebuild has its own identity:
run scans and native trials against the new child/configuration digests and keep
the inventory with those results. An unchanged version string is not sufficient
to transfer exact-image qualification.

The source still uses Milvus 2.5.27 and Go 1.26.12 with CGO and the upstream native
libraries. Build tags are `dynamic,sonic,with_jemalloc,bytedance_tango`; the embedded
etcd overlay and root/child module graph are part of the compilation. OS updates
come from the signed snapshot and reviewed package locks, not the source patch
alone. No CVE exclusion or risk acceptance is configured by the recipe.

See [qualification-r2.md](qualification-r2.md) and
[qualification-r2.json](qualification-r2.json) for the exact portable build's
scans and native component upgrade/rollback checks. Full Engine r2 coverage and
maintainer acceptance remain separate gates.

## Historical qualification (LAB r1)

See [qualification.md](qualification.md) and [qualification.json](qualification.json).
Native component checks passed on AMD64 and ARM64. Full Apache Engine integration
passed on AMD64; the ARM64 integrated trial used an existing OPS 0.9.0 Slim
Trustable profile. These are different scopes. Operator acceptance, full Apache
ARM64 profile coverage and the complete client/version matrix remain separate.
No customer identifiers, credentials, operational receipts or backup contents
are included in this contribution.

## Before enabling the image by default

1. Review the dependency changes, embedded etcd API migration, licenses and notices.
2. Review and approve this build recipe and its exact-artifact qualification,
   select Apache registry ownership, and merge the source contribution.
3. After Apache review/merge and the maintainer's publication approval, publish
   and verify the multiarchitecture image index and both child digests.
4. In a coordinated change, update `deploy/milvus/milvus.yaml` and
   `deploy/milvus-slim/milvus.yaml` here and `opsroot.json` in
   `apache/openserverless-task`, branch `0.9.0`, to the published immutable index.
5. Recheck both profiles, backup/recovery, authorization and data compatibility.
   Operator resume does not itself switch an existing Milvus Deployment; existing
   installations need a separately reviewed image-only rollout with backup.

This draft deliberately supplies no fictitious registry URI and makes no live
rollout, tag, image publication or security exception.
