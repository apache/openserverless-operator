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
# Milvus portable build r2 — exact-artifact qualification

Recorded 23 December 2026 for `2.5.27-openserverless-security-r2`.
Developer component checks passed; Apache review and operator release approval
remain pending. [qualification-r2.json](qualification-r2.json) identifies the
complete OCI index, both runtime manifests/configurations, executable hashes,
actual build-context checksums and frozen scanner inputs.

| Architecture | Historical original Critical / High | r2 Critical / High | r2 Medium / Low |
| --- | --- | --- | --- |
| AMD64 | 4 / 79 | 0 / 0 | 37 / 15 |
| ARM64 | 4 / 79 | 0 / 0 | 37 / 14 |

Trivy 0.76.2 scanned both exact new runtime manifests offline with no advisory
exclusion, severity override or risk acceptance. Scanner and database checksums
were verified before and after; caches were unchanged. The retained original
comparison uses that same frozen generation. Its 48-hour freshness limit is
24 December 2026 at 00:59:44 UTC; these are dated package-inventory results,
not proof that no vulnerability exists. Other Engine images and the separately
documented import/RBAC advisory remain outside this Critical/High correction.

## Portable build and artifact identity

The normal `build.py` entry point produced a local AMD64/ARM64 OCI archive using
standalone BuildKit. The actual build context exactly matches commit
`d198da195e60b2c86264225827b8fecc1c09ac68`; its immediate source follow-up removes
only a trailing blank line from the Dockerfile. The runtime build instructions
are unchanged. Future rebuilds have new identities and require their own checks.

Every OCI blob/descriptor was verified, both platform/configuration identities
matched, the upstream entrypoint/environment/working-directory contract was
retained and BuildKit provenance covered both runtime manifests. There is one
file-bearing filesystem layer plus an empty configuration tar layer per runtime;
no superseded executable copy is retained in a lower layer. Corrupt metadata,
wrong architecture, missing provenance, unreferenced blobs and additional
file-bearing layers are rejected by the recipe tests.

Native test transport and scan layouts select one runtime at a time without
changing its manifest, configuration or layer bytes. The complete original OCI
archive and provenance remain retained on the LAB. No image was pushed.

## Native component trial on each architecture

AMD64 ran on the native LAB host. ARM64 ran on a dedicated temporary native
ARM64 VM. Each test used one disposable container with no network access,
no published ports, dropped capabilities, no-new-privileges, bounded memory/PIDs
and read-only fixture mounts. No existing Engine Deployment was changed.

Both architectures passed the same three-phase compatibility protocol against
fresh synthetic data, with external etcd 3.5.17 and SeaweedFS 3.97 S3 storage:

1. The original upstream executable created, flushed and searched two vectors.
2. The r2 executable read the original data, wrote and flushed another vector,
   then read it back with strong consistency and bounded polling.
3. The original executable was restored inside the fixture and read both the
   original vectors and the new vector written by r2.

Each phase exercised tenant lifecycle, allowed access to its own database,
rejection of anonymous requests and rejection of unauthorized cross-database
writes. External etcd prefix restrictions and authenticated access passed.
Unauthenticated S3 access was refused and persisted Milvus insert objects were
observed. Graceful shutdown/restart passed in all three phases. The trial
containers and owned image references were removed after evidence collection;
pre-existing ARM64 fixtures/images were retained.

The runtime image contains the collected license/notice inventory: 245 sets on
AMD64 and 242 on ARM64. This supports Apache's license/notice review and is not
a replacement for it.

## Scope and next gates

Full Engine trials in [qualification.md](qualification.md) concern historical
**r1** digests. They are relevant compatibility context, not exact-image full
Engine qualification for r2. The full Apache Engine profiles, complete upstream
Milvus test suite, client/version matrix and operator acceptance were not run
for these r2 digests. Keep those gates separate from component results.

Apache review/merge, registry ownership, publication approval and final immutable
digest verification precede changes to released distribution bindings. Running
installations remain unchanged. The source recipe does not authorize rollout.
