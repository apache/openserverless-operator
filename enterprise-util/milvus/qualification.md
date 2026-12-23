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
# Milvus security candidate — retained technical evidence

Recorded 23 December 2026. Developer checks passed; this is not operator release
approval. `qualification.json` identifies the exact OCI artifacts.

| Architecture | Original Critical / High | Candidate Critical / High | Medium / Low |
| --- | --- | --- | --- |
| AMD64 | 4 / 79 | 0 / 0 | 37 / 15 |
| ARM64 | 4 / 79 | 0 / 0 | 37 / 14 |

Trivy 0.76.2 used the same frozen database generation before and after.
First database expiry: 24 December 2026 at 00:59:44 UTC. No advisory exclusion,
severity override or risk acceptance was applied. No new package/advisory matches
were introduced in that comparison. These are dated package-inventory results,
not proof that no vulnerability exists. Other Engine images are outside this
component result; the separately documented import/RBAC advisory is also outside
this Critical/High correction scope.

## Native component checks on both architectures

Startup/library loading, vector insert/search, flush and restart/readback passed.
The corrected executable read vectors created by the original 2.5.27 executable.
Anonymous requests and unauthorized cross-database writes were rejected. External
etcd 3.5.17 authentication with prefix-restricted access and SeaweedFS 3.97 S3
storage/authentication were tested. Focused upstream etcd utility package tests
passed on AMD64; the complete upstream Milvus suite was not run.

## Integrated AMD64 full Apache Engine trial

Tasks commit `3bb813d73e6f1bffeca21208d42e81c9f2062ad3` and Operator commit
`47e12d9a55e86554f39e4977a9229c0269bbb9a1` were used in an isolated native KVM LAB
VM. Controller/Invoker, Kafka/ZooKeeper, CouchDB, Milvus/Pulsar, external etcd,
SeaweedFS and Node.js 22 actions ran with the full profile. Twenty PVC identities
were preserved. Vector upgrade/write/readback, Engine action access, anonymous
and cross-tenant denial, Operator/Milvus restart and a complete VM reboot passed.
Offline baseline recovery restored the original image, data and authorization.
The single-node LAB used one etcd replica; this is not an HA/load qualification.

## Integrated ARM64 existing OPS Slim trial

A separately authorized existing native ARM64 OPS 0.9.0 Slim Trustable profile
was tested. Only Milvus was stopped for a cold backup and temporarily switched.
The original executable read back the candidate's new synthetic vector after
rollback. Original configuration, PVC identities, credentials, service and network
policy specs were preserved. Synthetic databases/users/roles/collections/objects,
the candidate-only ReplicaSet, imported image references and the one remote
working directory were removed. The original Milvus image is running again.

The backup was encrypted on the LAB and authenticated decryption, every file hash
and the PVC archive structure were verified. A separate synthetic vector-record
replay passed. A full live restore of real business data was not performed. The
baseline had two databases, no collections and an empty Milvus vector bucket.
Operator, Controller, gateway, other workloads, node and VM were not restarted.
This does not substitute for a fresh full Apache ARM64 installation trial.

## Recovered preliminary failures and limits

The AMD64 trial first stopped on parent-versus-child digest verification and on
containerd canonical image naming; both checks were corrected and the same tests
passed. ARM64 cold-backup comparison first failed on empty-valued etcd keys; the
original service was restored, the comparator corrected and the backup repeated
successfully. No failed attempt is counted as a PASS. Operational logs and receipts
are retained privately rather than embedded in this public contribution.

Image publication, reviewed distribution bindings, full ARM64 Apache profile,
client/version matrix and operator acceptance remain pending. A rebuild or new
registry index must be compared to these exact artifacts and requalified as
appropriate. Do not infer publication or deployment safety from the source patch.
