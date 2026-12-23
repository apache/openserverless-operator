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
"""Prepare verified Milvus sources and an explicit etcd overlay, without networking."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(archive, etcd_serve, output):
    here = Path(__file__).resolve().parent
    pins = json.loads((here / "inputs.json").read_text())
    if digest(archive) != pins["source_sha256"]:
        raise ValueError("Milvus source archive differs from the reviewed input")
    if digest(etcd_serve) != pins["etcd_serve_before_sha256"]:
        raise ValueError("Use the unmodified etcd 3.6.18 embed/serve.go input")
    for name, expected in pins["patches"].items():
        if digest(here / name) != expected:
            raise ValueError("Patch checksum mismatch: " + name)
    # Never overwrite an existing workspace. Failures retain their partial output.
    output.mkdir()
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        for member in members:
            if Path(member.name).parts[0] != pins["source_root"]:
                raise ValueError("Unexpected source archive root")
        bundle.extractall(output, members=members, filter="data")
    source = output / pins["source_root"]
    subprocess.run(["git", "-C", str(source), "apply", str(here / "source.patch")], check=True)
    for name, expected in pins["patched_files"].items():
        if digest(source / name) != expected:
            raise ValueError("Patched source mismatch: " + name)
    overlay = output / "etcd-overlay"
    (overlay / "embed").mkdir(parents=True)
    (overlay / "embed/serve.go").write_bytes(etcd_serve.read_bytes())
    subprocess.run(["git", "-C", str(overlay), "apply", str(here / "embedded-etcd.patch")], check=True)
    if digest(overlay / "embed/serve.go") != pins["etcd_serve_after_sha256"]:
        raise ValueError("Patched etcd source mismatch")
    return source, overlay


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--etcd-serve", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source, overlay = prepare(args.archive.resolve(), args.etcd_serve.resolve(), args.output.resolve())
    print("Prepared source:", source)
    print("Read-only etcd build overlay:", overlay / "embed/serve.go")
