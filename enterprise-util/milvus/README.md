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

## Build and package boundaries

The LAB compiled `./cmd/main.go` with Go 1.26.12, CGO enabled and the native
Milvus 2.5.27 library set for the selected architecture. Build tags were
`dynamic,sonic,with_jemalloc,bytedance_tango`; linker flags included
`-checklinkname=0 -r /milvus/lib`, `MilvusVersion=2.5.27` and
`BuildTags=2.5.27-security-lab1` in `github.com/milvus-io/milvus/cmd/milvus`.
The entire root dependency graph, the child `pkg` module and the etcd overlay
must participate in the build. Retain the source archive, resolved module
inventory, compiler identity, native library inputs and executable build info.

The LAB also updated Ubuntu 22.04 packages using signed repositories and rebuilt
a flattened filesystem image, replacing the executable without retaining the
old binary in lower image layers. The source patch alone does **not** implement
those OS fixes. This directory prepares source inputs only: it is not yet a
portable image build pipeline, and a fresh rebuild is a new image that requires
its own scans and qualification. Do not equate rebuilt bytes to the tested
artifacts merely because the source version matches.

## Retained qualification

See [qualification.md](qualification.md) and [qualification.json](qualification.json).
Native component checks passed on AMD64 and ARM64. Full Apache Engine integration
passed on AMD64; the ARM64 integrated trial used an existing OPS 0.9.0 Slim
Trustable profile. These are different scopes. Operator acceptance, full Apache
ARM64 profile coverage and the complete client/version matrix remain separate.
No customer identifiers, credentials, operational receipts or backup contents
are included in this contribution.

## Before enabling the image by default

1. Review the dependency changes, embedded etcd API migration, licenses and notices.
2. Select the Apache image build/registry ownership and complete a reproducible
   image recipe, including OS inputs. Rebuilds require fresh exact-image evidence.
3. Publish and verify the multiarchitecture image index and both child digests.
4. In a coordinated change, update `deploy/milvus/milvus.yaml` and
   `deploy/milvus-slim/milvus.yaml` here and `opsroot.json` in
   `apache/openserverless-task`, branch `0.9.0`, to the published immutable index.
5. Recheck both profiles, backup/recovery, authorization and data compatibility.
   Operator resume does not itself switch an existing Milvus Deployment; existing
   installations need a separately reviewed image-only rollout with backup.

This draft deliberately supplies no fictitious registry URI and makes no live
rollout, tag, image publication or security exception.
