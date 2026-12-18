#!/usr/bin/env bash
# Generate Python gRPC stubs from the vendored OpenShell 0.1.12 protos.
# Output goes to src/address_unknown/gen, which Git ignores.
set -euo pipefail
cd "$(dirname "$0")/.."

out=src/address_unknown/gen
rm -rf "$out"
mkdir -p "$out"
uv run python -m grpc_tools.protoc -I proto \
  --python_out="$out" --grpc_python_out="$out" \
  proto/extension.proto proto/supervisor_middleware.proto

# protoc writes flat imports; make them package-relative.
sed -i -E 's/^import (extension_pb2|supervisor_middleware_pb2) as/from . import \1 as/' "$out"/*.py
touch "$out/__init__.py"
echo "generated: $(ls "$out" | tr '\n' ' ')"
