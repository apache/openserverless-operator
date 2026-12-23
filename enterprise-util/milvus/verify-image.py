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
"""Verify every OCI blob and the two runtime architectures before qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

EXPECTED_ENV = {
    "PATH": "/milvus/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "LD_LIBRARY_PATH": "/milvus/lib::/usr/lib",
    "LD_PRELOAD": ":/milvus/lib/libjemalloc.so",
    "MALLOC_CONF": "background_thread:true",
}


def inspect(archive):
    with tarfile.open(archive, "r") as bundle:
        members = {}
        for member in bundle.getmembers():
            name = member.name.removeprefix("./")
            if name in members or name.startswith("/") or ".." in Path(name).parts:
                raise ValueError("Unsafe/duplicate OCI member")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("OCI archive must contain regular files only")
            members[name] = member
        for name, member in members.items():
            if not name.startswith("blobs/sha256/"):
                continue
            h = hashlib.sha256()
            with bundle.extractfile(member) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
            if h.hexdigest() != name.rsplit("/", 1)[1]:
                raise ValueError("Corrupt OCI blob: " + name)

        def read(name):
            member = members[name]
            if member.size > 16 * 1024 * 1024:
                raise ValueError("Oversized OCI metadata")
            return json.load(bundle.extractfile(member))

        referenced = set()

        def blob(descriptor):
            digest = descriptor["digest"]
            if not digest.startswith("sha256:") or len(digest) != 71:
                raise ValueError("Unsupported OCI digest")
            name = "blobs/sha256/" + digest[7:]
            if members[name].size != descriptor["size"]:
                raise ValueError("OCI descriptor size mismatch")
            referenced.add(name)
            return name

        found = {}
        attestations = []
        seen = set()

        def visit(descriptor):
            name = blob(descriptor)
            if name in seen:
                raise ValueError("Repeated OCI manifest descriptor")
            seen.add(name)
            doc = read(name)
            if "manifests" in doc:
                for entry in doc["manifests"]:
                    visit(entry)
                return
            config = read(blob(doc["config"]))
            for layer in doc["layers"]:
                blob(layer)
            if config.get("architecture") == "unknown":
                annotations = descriptor.get("annotations", {})
                if annotations.get("vnd.docker.reference.type") != "attestation-manifest":
                    raise ValueError("Unknown OCI platform is not an attestation")
                attestations.append(annotations["vnd.docker.reference.digest"])
                return
            arch = config["architecture"]
            if arch not in ("amd64", "arm64") or arch in found or config.get("os") != "linux":
                raise ValueError("Unexpected or repeated runtime platform")
            platform = descriptor.get("platform", {})
            if platform and (platform.get("architecture") != arch or platform.get("os") != "linux"):
                raise ValueError("Descriptor/config platform mismatch")
            runtime = config["config"]
            environment = dict(x.split("=", 1) for x in runtime["Env"])
            if environment != EXPECTED_ENV or runtime.get("Entrypoint") != ["/tini", "--"] or runtime.get("WorkingDir") != "/milvus/":
                raise ValueError("Upstream runtime contract changed")
            if not doc["layers"]:
                raise ValueError("Runtime filesystem is missing")
            # BuildKit can add empty tar layers for image configuration commands.
            # Only the first layer may contain filesystem entries: no lower copy
            # of a replaced binary may survive in the distributed image.
            for layer in doc["layers"][1:]:
                with tarfile.open(fileobj=bundle.extractfile(blob(layer)), mode="r|*") as extra:
                    if next(iter(extra), None) is not None:
                        raise ValueError("Runtime filesystem was not flattened")
            found[arch] = {"manifest": descriptor["digest"], "config": doc["config"]["digest"],
                           "layer": doc["layers"][0]["digest"], "platform": "linux/" + arch}

        index = read("index.json")
        for descriptor in index["manifests"]:
            visit(descriptor)
        if set(found) != {"amd64", "arm64"}:
            raise ValueError("Both AMD64 and ARM64 runtimes are required")
        allowed = {entry["manifest"] for entry in found.values()}
        if set(attestations) != allowed:
            raise ValueError("Build provenance is missing or targets an unknown runtime")
        if {name for name in members if name.startswith("blobs/")} != referenced:
            raise ValueError("OCI archive contains unreferenced blobs")
    with Path(archive).open("rb") as stream:
        archive_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"state": "built_not_qualified", "archive_sha256": archive_sha,
            "runtimes": found, "provenance_manifests": len(attestations),
            "publication": "not performed", "native_tests_and_scans": "required for these exact new digests"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = inspect(args.archive)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print("Verified both runtime architectures and OCI integrity; qualification is still required")
