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
import copy
import hashlib
import gzip
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("verify_image", Path(__file__).with_name("verify-image.py"))
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class OCIIdentityChecks(unittest.TestCase):
    def archive(self, path, *, corrupt=False, mismatch=False, provenance=True, lower_layer=False, extra_blob=False, empty_metadata=False):
        files = {}

        def put(value, media):
            raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode()
            digest = hashlib.sha256(raw).hexdigest()
            files["blobs/sha256/" + digest] = raw
            return {"mediaType": media, "digest": "sha256:" + digest, "size": len(raw)}

        runtimes = []
        for arch in ("amd64", "arm64"):
            config = {"architecture": arch, "os": "linux", "config": {
                "Env": [key + "=" + value for key, value in verifier.EXPECTED_ENV.items()],
                "Entrypoint": ["/tini", "--"], "WorkingDir": "/milvus/"}}
            c = put(config, "application/vnd.oci.image.config.v1+json")
            layer = put((arch + " fixture").encode(), "application/vnd.oci.image.layer.v1.tar+gzip")
            layers = [layer]
            if lower_layer:
                lower = io.BytesIO()
                with tarfile.open(fileobj=lower, mode="w") as archive:
                    info = tarfile.TarInfo("milvus/bin/old-milvus")
                    info.size = 3
                    archive.addfile(info, io.BytesIO(b"old"))
                layers.append(put(gzip.compress(lower.getvalue()), "application/vnd.oci.image.layer.v1.tar+gzip"))
            if empty_metadata:
                empty = io.BytesIO()
                with tarfile.open(fileobj=empty, mode="w"):
                    pass
                layers.append(put(gzip.compress(empty.getvalue()), "application/vnd.oci.image.layer.v1.tar+gzip"))
            manifest = put({"schemaVersion": 2, "config": c, "layers": layers},
                           "application/vnd.oci.image.manifest.v1+json")
            manifest["platform"] = {"os": "linux", "architecture": "arm64" if mismatch and arch == "amd64" else arch}
            runtimes.append(manifest)
        entries = copy.deepcopy(runtimes)
        if provenance:
            for runtime in runtimes:
                c = put({"architecture": "unknown", "os": "unknown"}, "application/vnd.oci.image.config.v1+json")
                a = {}
                a["annotations"] = {"vnd.docker.reference.type": "attestation-manifest", "vnd.docker.reference.digest": runtime["digest"]}
                # Give each fixture provenance a distinct blob, as real subjects differ.
                doc = {"schemaVersion": 2, "config": c, "layers": [], "fixtureSubject": runtime["digest"]}
                a.update(put(doc, "application/vnd.oci.image.manifest.v1+json"))
                entries.append(a)
        if extra_blob:
            put(b"unreferenced fixture", "application/octet-stream")
        files["index.json"] = json.dumps({"schemaVersion": 2, "manifests": entries}).encode()
        if corrupt:
            first = next(name for name in files if name.startswith("blobs/"))
            files[first] += b"corrupt"
        with tarfile.open(path, "w") as archive:
            for name, data in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))

    def test_complete_multiarch_is_still_unqualified(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.tar"
            self.archive(path)
            result = verifier.inspect(path)
            self.assertEqual(result["state"], "built_not_qualified")
            self.assertEqual(set(result["runtimes"]), {"amd64", "arm64"})

    def test_empty_configuration_layer_preserves_flattened_filesystem(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.tar"
            self.archive(path, empty_metadata=True)
            self.assertEqual(verifier.inspect(path)["state"], "built_not_qualified")

    def test_corrupt_blob_is_rejected(self):
        self.reject(corrupt=True)

    def test_descriptor_config_architecture_mismatch_is_rejected(self):
        self.reject(mismatch=True)

    def test_missing_provenance_is_rejected(self):
        self.reject(provenance=False)

    def test_unreferenced_blob_is_rejected(self):
        self.reject(extra_blob=True)

    def test_superseded_binary_layers_are_rejected(self):
        self.reject(lower_layer=True)

    def reject(self, **kwargs):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.tar"
            self.archive(path, **kwargs)
            with self.assertRaises(ValueError):
                verifier.inspect(path)


if __name__ == "__main__":
    unittest.main()
