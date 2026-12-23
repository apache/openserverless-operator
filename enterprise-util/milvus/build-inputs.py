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
"""Verify recipe inputs and configure the isolated build (no host operations)."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

RECIPE = Path("/recipe")
PINS = json.loads((RECIPE / "build-inputs.json").read_text())
SOURCE_PINS = json.loads((RECIPE / "inputs.json").read_text())


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError("Input checksum mismatch: " + str(path))


if sys.argv[1] == "prepare":
    for name, expected in SOURCE_PINS["patches"].items():
        verify(RECIPE / name, expected)
    for item in PINS["downloads"]:
        archive = Path("/inputs") / item["name"]
        verify(archive, item["sha256"])
        dest = Path(item["directory"])
        dest.mkdir(exist_ok=True)
        subprocess.run(["tar", "-xzf", str(archive), "--strip-components=1", "-C", str(dest)], check=True)
    subprocess.run(["git", "-C", "/src", "apply", str(RECIPE / "source.patch")], check=True)
    for name, expected in SOURCE_PINS["patched_files"].items():
        verify(Path("/src") / name, expected)
    kafka = Path("/kafka-headers/librdkafka")
    kafka.mkdir()
    for path in Path("/kafka-headers/src").glob("*.h"):
        (kafka / path.name).write_bytes(path.read_bytes())
    pc = Path("/pkgconfig")
    pc.mkdir()
    for name, version, library, flags in (
        ("milvus_core", "2.5.27", "milvus_core", "-I/src/internal/core/src"),
        ("rdkafka", "2.6.1", "rdkafka", "-I/kafka-headers"),
        ("rocksdb", "6.29.5", "rocksdb", "-I/rocks-headers/include"),
    ):
        (pc / (name + ".pc")).write_text("Name: " + name + "\nDescription: Pinned Milvus native interface\nVersion: " + version
                                          + "\nLibs: -L/target/milvus/lib -l" + library + "\nCflags: " + flags + "\n")
elif sys.argv[1] == "etcd-overlay":
    module = Path("/modules/go.etcd.io/etcd/server/v3@v3.6.18/embed/serve.go")
    verify(module, SOURCE_PINS["etcd_serve_before_sha256"])
    overlay = Path("/overlay/embed")
    overlay.mkdir(parents=True)
    (overlay / "serve.go").write_bytes(module.read_bytes())
    subprocess.run(["git", "-C", "/overlay", "apply", str(RECIPE / "embedded-etcd.patch")], check=True)
    verify(overlay / "serve.go", SOURCE_PINS["etcd_serve_after_sha256"])
else:
    raise ValueError("Unsupported build phase")
