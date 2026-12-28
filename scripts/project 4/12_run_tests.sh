#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/_common.sh"
python_ready
# No argument = all tests including Java/Docker. --frontend-ai-only = UI + Python.
[[ $# -le 1 ]] || fail "Usage: 12_run_tests.sh [--frontend-ai-only]"
case "${1:-}" in
    "") check_args=(--p3-live) ;;
    --frontend-ai-only) check_args=() ;;
    *) fail "Usage: 12_run_tests.sh [--frontend-ai-only]" ;;
esac
if [[ "${1:-}" != --frontend-ai-only ]]; then
    for port in 8080 8081 8082 8083 8084 8085 8086 8087 8888 5173; do check_free "$port"; done
fi
exec "$P4_PYTHON" scripts/verify-project4.py "${check_args[@]}"
