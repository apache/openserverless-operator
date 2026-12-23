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
"""Download checksum-pinned public inputs into a dedicated build directory."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import urllib.parse
import urllib.request


class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            raise ValueError("Refusing a non-HTTPS redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(output):
    recipe = Path(__file__).resolve().parent
    pins = json.loads((recipe / "build-inputs.json").read_text())
    output.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(HTTPSOnly())
    for item in pins["downloads"] + pins.get("license_inputs", []):
        destination = output / item["name"]
        if destination.exists():
            if digest(destination) != item["sha256"]:
                raise ValueError("Existing input differs from its pin: " + item["name"])
            continue
        partial = destination.with_suffix(destination.suffix + ".partial")
        if partial.exists():
            raise ValueError("Partial input exists; inspect it first: " + str(partial))
        with opener.open(item["url"], timeout=120) as source, partial.open("xb") as target:
            shutil.copyfileobj(source, target)
        if digest(partial) != item["sha256"]:
            raise ValueError("Downloaded input failed its checksum: " + item["name"])
        partial.rename(destination)
        print("Verified", item["name"], flush=True)
    return pins


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    fetch(parser.parse_args().output.resolve())
