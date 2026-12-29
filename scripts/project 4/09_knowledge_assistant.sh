#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/_common.sh"
[[ $# -eq 0 || ( $# -eq 1 && "$1" == --offline ) ]] || fail "Usage: 09_knowledge_assistant.sh [--offline]"
python_ready
check_free 8087
wait_for_url api-gateway http://127.0.0.1:8080/actuator/health
if [[ "${1:-}" == --offline ]]; then
    exec "$P4_PYTHON" scripts/start-project4.py --offline
fi

require ollama
ollama_pid=""
assistant_pid=""
cleanup() {
    trap - EXIT INT TERM
    for pid in "$assistant_pid" "$ollama_pid"; do
        if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export OLLAMA_HOST=127.0.0.1:11434
mkdir -p .local-development/logs
if ! healthy http://127.0.0.1:11434/api/tags; then
    echo "Starting the local Ollama model server..."
    ollama serve >.local-development/logs/ollama.log 2>&1 &
    ollama_pid=$!
    wait_for_url Ollama http://127.0.0.1:11434/api/tags "$ollama_pid"
fi
for model in "${P4_LLM_MODEL:-qwen2.5:7b}" nomic-embed-text; do
    if ! ollama show "$model" >/dev/null 2>&1; then
        echo "Downloading the free local model $model (first run only)..."
        ollama pull "$model"
    fi
done
"$P4_PYTHON" scripts/start-project4.py &
assistant_pid=$!
wait "$assistant_pid"
