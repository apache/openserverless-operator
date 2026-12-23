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
"""Retain license/notice files for the exact compiled Go modules and build inputs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

out = Path("/out/licenses")
out.mkdir()
built = {"github.com/milvus-io/milvus"}
for line in Path("/out/build-info.txt").read_text().splitlines():
    fields = line.split()
    if len(fields) >= 2 and fields[0] == "dep":
        built.add(fields[1])
raw = subprocess.check_output(["go", "list", "-mod=readonly", "-m", "-json", *sorted(built)], text=True)
decoder = json.JSONDecoder()
modules = {}
while raw.strip():
    item, end = decoder.raw_decode(raw.lstrip())
    raw = raw.lstrip()[end:]
    modules[item["Path"]] = item


def retain(name, version, directory):
    key = hashlib.sha256(name.encode()).hexdigest()[:12] + "-" + re.sub(r"[^A-Za-z0-9._-]", "_", name)
    files = [f for f in directory.iterdir() if f.is_file() and
             f.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS"))]
    override = json.loads(Path("/recipe/build-inputs.json").read_text()).get("license_overrides", {}).get(name)
    if override:
        if version != override["version"]:
            raise ValueError("License override version mismatch for " + name)
        path = (Path("/inputs") / override["input"]) if "input" in override else directory / override["module_file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != override["sha256"]:
            raise ValueError("License override checksum mismatch for " + name)
        files.append(path)
        if override.get("license_text") == "milvus-apache-2.0":
            files.append(Path("/src/LICENSE"))
    elif not any(f.name.upper().startswith(("LICENSE", "LICENCE", "COPYING")) for f in files):
        raise ValueError("Missing license input for " + name)
    target = out / key
    target.mkdir()
    saved = {}
    for path in sorted(files):
        data = path.read_bytes()
        (target / path.name).write_bytes(data)
        saved[path.name] = hashlib.sha256(data).hexdigest()
    return {"module": name, "version": version, "directory": key, "files": saved}


records = []
for name in sorted(built):
    item = modules[name]
    effective = item.get("Replace", item)
    directory = Path(effective.get("Dir", item.get("Dir", "")))
    # The local Milvus child module shares the upstream repository license.
    if directory == Path("/src/pkg"):
        directory = Path("/src")
    record = retain(name, effective.get("Version", "2.5.27-source"), directory)
    if "Replace" in item:
        record["replacement"] = effective["Path"]
    records.append(record)
records.append(retain("Go toolchain", "go1.26.12", Path("/usr/local/go")))
for item in json.loads(Path("/recipe/build-inputs.json").read_text())["downloads"]:
    records.append(retain("build-input:" + item["name"], item["sha256"], Path(item["directory"])))
(out / "LICENSES.json").write_text(json.dumps(records, indent=2) + "\n")
print("Retained license/notice sets:", len(records))
