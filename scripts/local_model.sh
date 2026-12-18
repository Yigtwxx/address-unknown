#!/usr/bin/env bash
# Points the project's OpenClaw profile at a local model served by Ollama, for
# the local model runs (scripts/phase4_steered.sh variants local-qwen and
# local-nemotron). Changes nothing else, and no other OpenClaw profile.
#
#   bash scripts/local_model.sh MODEL [CONTEXT]
#
# MODEL is an Ollama tag such as nemotron-3-nano:30b; CONTEXT defaults to
# 32768 tokens (a run's prompts reach about 20000). OLLAMA_URL defaults to
# http://127.0.0.1:11434, the native API (not /v1, which breaks tool calls).
# Then: bash scripts/agent_run.sh NAME --model ollama/MODEL --thinking off
# Run inside WSL from the repository root, after scripts/setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

MODEL="${1:?usage: local_model.sh MODEL [CONTEXT]}"
CONTEXT="${2:-32768}"
URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
curl -sf -m 5 "$URL/api/version" >/dev/null || {
  echo "no Ollama at $URL (start it, or set OLLAMA_URL)" >&2
  exit 2
}
batch=$(mktemp)
trap 'rm -f "$batch"' EXIT
python3 - "$MODEL" "$CONTEXT" "$URL" > "$batch" <<'PY'
import json, sys

model, context, url = sys.argv[1], int(sys.argv[2]), sys.argv[3]
entry = {
    "id": model,
    "name": model,
    "contextWindow": context,
    "maxTokens": 8192,
    "params": {"num_ctx": context, "keep_alive": "30m"},
}
provider = {
    "baseUrl": url,
    "api": "ollama",
    "apiKey": "ollama-local",
    "timeoutSeconds": 1800,
    "models": [entry],
}
print(json.dumps([{"path": "models.providers.ollama", "value": provider}]))
PY
openclaw config set --batch-file "$batch" >/dev/null
openclaw config validate
openclaw models list 2>&1 | grep -F "ollama/$MODEL" || {
  echo "OpenClaw does not list ollama/$MODEL" >&2
  exit 1
}
