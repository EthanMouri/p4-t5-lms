#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/_common.sh"
[[ $# -eq 0 || ( $# -eq 1 && "$1" == --offline ) ]] || fail "Usage: quick_set_up.sh [--offline]"
bash "$P4_SCRIPTS/00_prepare.sh" "$@"
python_ready
logdir="$ROOT/.local-development/logs"
mkdir -p "$logdir"
pids=()
names=()
cleanup() {
    trap - EXIT INT TERM
    # Reverse order, and only stop the processes this invocation started.
    local i
    for ((i=${#pids[@]}-1; i>=0; i--)); do kill "${pids[i]}" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
    echo "Stopped Project 4 applications started here. Docker and saved data remain."
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

start() {
    local name="$1" file="$2" url="$3"
    shift 3
    echo "Starting $name (see .local-development/logs/$name.log)"
    bash "$P4_SCRIPTS/$file" "$@" >"$logdir/$name.log" 2>&1 &
    local pid=$!
    pids+=("$pid")
    names+=("$name")
    if ! wait_for_url "$name" "$url" "$pid"; then
        tail -n 30 "$logdir/$name.log" >&2 || true
        fail "$name failed to start."
    fi
}

start configuration-server 01_configuration_server.sh http://127.0.0.1:8888/actuator/health
start identity-service 02_identity_service.sh http://127.0.0.1:8081/actuator/health
start course-service 03_course_service.sh http://127.0.0.1:8082/actuator/health
start content-service 04_content_service.sh http://127.0.0.1:8083/actuator/health
start enrollment-assessment-service 05_enrollment_assessment_service.sh http://127.0.0.1:8084/actuator/health
start review-service 06_review_service.sh http://127.0.0.1:8085/actuator/health
start notification-reporting-service 07_notification_reporting_service.sh http://127.0.0.1:8086/actuator/health
start api-gateway 08_api_gateway.sh http://127.0.0.1:8080/actuator/health

# Model downloads may take longer than a normal service startup. Prepare them in
# the foreground so progress is visible and the assistant's health timer starts after.
if [[ "${1:-}" != --offline ]]; then
    export OLLAMA_HOST=127.0.0.1:11434
    if ! healthy http://127.0.0.1:11434/api/tags; then
        ollama serve >"$logdir/ollama.log" 2>&1 &
        pids+=("$!"); names+=(ollama)
        wait_for_url Ollama http://127.0.0.1:11434/api/tags "$!"
    fi
    for model in "${P4_LLM_MODEL:-qwen2.5:7b}" nomic-embed-text; do
        if ! ollama show "$model" >/dev/null 2>&1; then
            echo "Downloading $model (first run only)..."
            ollama pull "$model"
        fi
    done
fi
start knowledge-assistant 09_knowledge_assistant.sh http://127.0.0.1:8087/health "$@"
start frontend 10_frontend.sh http://127.0.0.1:5173/
if bash "$P4_SCRIPTS/11_verify_live.sh"; then
    echo ""
    echo "Project 4 is ready! Open http://localhost:5173"
else
    echo ""
    echo "WARNING: Applications started, but a live check FAILED. See the error above." >&2
    echo "Open http://localhost:5173 to troubleshoot; rerun 11_verify_live.sh in another terminal."
fi
echo "Keep this terminal open. Ctrl+C stops the applications (saved data stays)."
while true; do
    for i in "${!pids[@]}"; do
        kill -0 "${pids[i]}" 2>/dev/null || fail "${names[i]} stopped; check its log."
    done
    sleep 2
done
