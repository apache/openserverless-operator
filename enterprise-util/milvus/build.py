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
"""Build a local multiarchitecture OCI archive; never push or change a deployment."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import signal
import subprocess
import time


def load(name):
    path = Path(__file__).resolve().with_name(name + ".py")
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory on the build data disk")
    parser.add_argument("--builder", help="Existing Docker Buildx builder; no builder is created")
    parser.add_argument("--backend", choices=("buildx", "buildctl"), default="buildx")
    parser.add_argument("--address", help="Existing local unix:// BuildKit socket for buildctl")
    parser.add_argument("--ca-file", type=Path, help="Optional public build CA bundle, supplied as a secret mount")
    args = parser.parse_args()
    def cancel(signum, frame):
        raise KeyboardInterrupt("Image build interrupted")
    signal.signal(signal.SIGTERM, cancel)
    output = args.output.resolve()
    if any(character in str(path) for path in (output, args.ca_file or "") for character in (",", "\r", "\n")):
        raise ValueError("Use output/CA paths without commas or line breaks")
    # Keep enough headroom for source/module caches and both image filesystems.
    if shutil.disk_usage(output.parent).free < 25 * 1024 ** 3:
        raise ValueError("At least 25 GiB free is required on the selected build filesystem")
    if args.backend == "buildx":
        subprocess.run(["docker", "buildx", "version"], check=True)
    elif not args.address or not args.address.startswith("unix://") or args.builder:
        raise ValueError("buildctl requires an existing local unix:// socket and no --builder")
    else:
        subprocess.run(["buildctl", "--version"], check=True)
    output.mkdir()
    context = output / "context"
    context.mkdir()
    recipe = Path(__file__).resolve().parent
    names = ("Dockerfile", ".dockerignore", "build-inputs.json", "inputs.json", "build-inputs.py",
             "build-source.sh", "collect-licenses.py", "source.patch", "embedded-etcd.patch",
             "test-compatibility.patch", "runtime-amd64.tsv", "runtime-arm64.tsv")
    hashes = {}
    for name in names:
        data = (recipe / name).read_bytes()
        (context / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    pins = load("fetch-inputs").fetch(context / "inputs")
    for lock in pins["runtime_locks"].values():
        if hashes[lock["file"]] != lock["sha256"]:
            raise ValueError("Runtime package lock checksum mismatch")
    (output / "recipe-hashes.json").write_text(json.dumps(hashes, indent=2) + "\n")
    archive = output / "milvus-multiarch.oci.tar"
    if args.backend == "buildx":
        command = ["docker", "buildx", "build"]
        if args.builder:
            command += ["--builder", args.builder]
        if args.ca_file:
            command += ["--secret", "id=build_ca,src=" + str(args.ca_file.resolve())]
        command += ["--platform", "linux/amd64,linux/arm64", "--target", "image", "--provenance=mode=max",
                    "--metadata-file", str(output / "build-metadata.json"), "--progress", "plain",
                    "--output", "type=oci,dest=" + str(archive), str(context)]
    else:
        command = ["buildctl", "--addr", args.address, "build", "--frontend", "dockerfile.v0",
                   "--local", "context=" + str(context), "--local", "dockerfile=" + str(context),
                   "--opt", "platform=linux/amd64,linux/arm64", "--opt", "target=image",
                   "--opt", "attest:provenance=mode=max", "--metadata-file", str(output / "build-metadata.json"),
                   "--progress", "plain", "--output", "type=oci,dest=" + str(archive)]
        if args.ca_file:
            command += ["--secret", "id=build_ca,src=" + str(args.ca_file.resolve())]
    stopped_for_space = False
    with (output / "build.log").open("wb") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        (output / "build-process.json").write_text(json.dumps({"pid": process.pid, "state": "running"}) + "\n")
        try:
            while process.poll() is None:
                if shutil.disk_usage(output).free < 10 * 1024 ** 3:
                    stopped_for_space = True
                    process.terminate()
                    process.wait(timeout=60)
                    break
                time.sleep(5)
        except BaseException:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=60)
            (output / "build-process.json").write_text(json.dumps({"pid": process.pid, "state": "cancelled"}) + "\n")
            raise
    (output / "build-process.json").write_text(json.dumps({"pid": process.pid, "state": "stopped_for_space" if stopped_for_space else "failed" if process.returncode else "image_built_verification_pending"}) + "\n")
    if stopped_for_space:
        raise RuntimeError("Build stopped below 10 GiB free; original build log/output retained")
    if process.returncode:
        raise RuntimeError("Image build failed; inspect " + str(output / "build.log"))
    try:
        report = load("verify-image").inspect(archive)
    except Exception:
        (output / "build-process.json").write_text(json.dumps({"pid": process.pid, "state": "verification_failed"}) + "\n")
        raise
    (output / "image-inventory.json").write_text(json.dumps(report, indent=2) + "\n")
    (output / "build-process.json").write_text(json.dumps({"pid": process.pid, "state": "built_not_qualified"}) + "\n")
    print("Built and verified:", archive)
    print("Not published. Exact-image scans, native trials and maintainer review remain required.")
