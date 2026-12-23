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
set -euo pipefail
case "$TARGETARCH" in
  amd64) export CC=x86_64-linux-gnu-gcc CXX=x86_64-linux-gnu-g++; multiarch=x86_64-linux-gnu ;;
  arm64) export CC=aarch64-linux-gnu-gcc CXX=aarch64-linux-gnu-g++; multiarch=aarch64-linux-gnu ;;
  *) echo "Unsupported target architecture" >&2; exit 1 ;;
esac
export GOARCH="$TARGETARCH" CGO_ENABLED=1 GOPROXY=off GOENV=off GOWORK=off GOTOOLCHAIN=local
export TMPDIR=/tmp/build GOTMPDIR=/tmp/build
export PKG_CONFIG_PATH=/pkgconfig GOMODCACHE=/modules GOCACHE=/tmp/cache GOMAXPROCS=4
export CGO_LDFLAGS="-L/target/milvus/lib -Wl,-rpath-link,/target/milvus/lib -Wl,-rpath-link,/target/lib/$multiarch -Wl,-rpath-link,/target/usr/lib/$multiarch -Wl,-rpath-link,/target/usr/lib/$multiarch/openblas-pthread"
mkdir -p /out "$GOCACHE"
test "$(go env GOVERSION)" = go1.26.12
go build -mod=readonly -p 4 -buildvcs=false -tags dynamic,sonic,with_jemalloc,bytedance_tango \
  -ldflags='-checklinkname=0 -r /milvus/lib -X github.com/milvus-io/milvus/cmd/milvus.MilvusVersion=2.5.27 -X github.com/milvus-io/milvus/cmd/milvus.BuildTags=2.5.27-openserverless-security-r2' \
  -o /out/milvus ./cmd/main.go
go version -m /out/milvus >/out/build-info.txt
sha256sum /out/milvus >/out/executable.sha256
dpkg-query -W -f='${Package}\t${Version}\n' | LC_ALL=C sort >/out/compiler-packages.tsv
python3 /recipe/collect-licenses.py
