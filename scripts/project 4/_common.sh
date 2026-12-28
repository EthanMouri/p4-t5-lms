#!/usr/bin/env bash
# Shared helpers for the Project 4 launchers. Source this file; do not run it.
set -euo pipefail
P4_SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$P4_SCRIPTS/../.." && pwd)"
cd "$ROOT"

fail() { echo "ERROR: $*" >&2; exit 1; }
require() { command -v "$1" >/dev/null 2>&1 || fail "Install $1 and reopen your terminal."; }

# Git Bash otherwise rewrites Linux container paths and the Vite API path.
export MSYS2_ARG_CONV_EXCL="${MSYS2_ARG_CONV_EXCL:+$MSYS2_ARG_CONV_EXCL;}/usr/local/bin/"
export MSYS2_ENV_CONV_EXCL="${MSYS2_ENV_CONV_EXCL:+$MSYS2_ENV_CONV_EXCL;}VITE_API_URL"
export NO_PROXY="${NO_PROXY:+$NO_PROXY,}localhost,127.0.0.1"
export no_proxy="$NO_PROXY"

select_venv() {
    if [[ -x "$ROOT/.venv/Scripts/python.exe" ]]; then
        P4_PYTHON="$ROOT/.venv/Scripts/python.exe"
    else
        P4_PYTHON="$ROOT/.venv/bin/python"
    fi
}
select_venv

python_ready() {
    select_venv
    [[ -x "$P4_PYTHON" ]] || fail "Run 00_prepare.sh first."
    export LMS_PYTHON="$P4_PYTHON"
    # Native Windows Python passes this environment value to Git Bash unchanged.
    if command -v cygpath >/dev/null 2>&1; then
        export LMS_PYTHON="$(cygpath -m "$P4_PYTHON")"
    fi
}

# TCP check detects any listener, even if it isn't a healthy LMS service.
check_free() {
    "$P4_PYTHON" -c 'import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(s.connect_ex(("127.0.0.1",int(sys.argv[1]))) == 0)' "$1" ||
        fail "Port $1 is already in use. Stop the old application first."
}

healthy() {
    curl --fail --silent --max-time 3 "$1" >/dev/null 2>&1
}

wait_for_url() {
    local name="$1" url="$2" pid="${3:-}" attempt
    for ((attempt=0; attempt<150; attempt++)); do
        if [[ -n "$pid" ]] && ! kill -0 "$pid" 2>/dev/null; then
            echo "$name exited before it was ready." >&2
            return 1
        fi
        if healthy "$url"; then echo "$name is ready."; return 0; fi
        sleep 2
    done
    echo "$name did not become ready. Check its terminal or log." >&2
    return 1
}

launch_java() {
    local name="$1" port="$2"
    python_ready
    check_free "$port"
    if [[ "$name" != configuration-server ]]; then
        wait_for_url configuration-server http://127.0.0.1:8888/actuator/health
    fi
    if [[ "$name" != configuration-server && "$name" != identity-service ]]; then
        wait_for_url identity-service http://127.0.0.1:8081/actuator/health
    fi
    exec bash scripts/start-local-service.sh "$name" --packaged
}
