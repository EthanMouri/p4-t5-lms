#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/_common.sh"
[[ $# -eq 0 || ( $# -eq 1 && "$1" == --offline ) ]] || fail "Usage: 00_prepare.sh [--offline]"
for tool in docker java node npm curl; do require "$tool"; done
if [[ "${1:-}" != --offline ]]; then require ollama; fi
java -version 2>&1 | grep -E 'version "25([."-]|$)' >/dev/null || fail "Select JDK 25 (java -version)."
docker info >/dev/null 2>&1 || fail "Open Docker Desktop and wait until it is running."
docker compose version >/dev/null || fail "Docker Compose v2 is required."

if [[ ! -x "$P4_PYTHON" ]]; then
    echo "Creating the local Python environment..."
    if command -v python3.12 >/dev/null 2>&1; then
        python3.12 -m venv .venv
    elif command -v py >/dev/null 2>&1; then
        py -3.12 -m venv .venv
    else
        fail "Install Python 3.12 (on Windows include the Python launcher)."
    fi
fi
python_ready
"$P4_PYTHON" -c 'import sys; sys.exit(sys.version_info[:2] != (3,12))' || fail "The .venv must use Python 3.12. Remove only the old .venv and try again."

for port in 8888 8080 8081 8082 8083 8084 8085 8086 8087 5173; do check_free "$port"; done

# Never generate new passwords for previously initialized database volumes.
if [[ ! -f infrastructure/docker/.env ]]; then
    for volume in mysql-data mongodb-data; do
        if docker volume inspect "project3-learning-management-system_$volume" >/dev/null 2>&1; then
            fail "Existing LMS database found. Copy its original infrastructure/docker/.env here before continuing. Do not delete the volume."
        fi
    done
    (umask 077; "$P4_PYTHON" -c 'from pathlib import Path; import secrets; p=Path("infrastructure/docker/.env"); lines=Path(str(p)+".example").read_text().splitlines(); p.open("x").write("\n".join(line.split("=")[0]+"="+secrets.token_hex(24) if "=" in line else line for line in lines)+"\n")')
    echo "Created private local database passwords (infrastructure/docker/.env)."
fi
(cd infrastructure/docker && docker compose config --quiet) || fail "Complete infrastructure/docker/.env with your existing database passwords."
bash scripts/start-development-environment.sh

echo "Building the Java microservices (including the updated gateway)..."
bash ./mvnw -nsu clean install -DskipTests
# Reuse already installed packages, even on the first run with these launchers.
# Check the exact direct Python pins, transitive dependencies, and imports.
if "$P4_PYTHON" -c 'from importlib.metadata import version; from pathlib import Path; import sys; pins=[line.split("==",1) for line in Path("project4/requirements.txt").read_text().splitlines() if line.strip() and not line.startswith("#")]; sys.exit(not all(version(name.split("[")[0]) == wanted for name,wanted in pins))' >/dev/null 2>&1 &&
   "$P4_PYTHON" -m pip check >/dev/null 2>&1 &&
   "$P4_PYTHON" -c 'import fastapi, uvicorn, httpx, jwt, cryptography, pypdf, multipart, langchain_core, prometheus_client, pytest, pytest_cov, snowballstemmer, pydantic, yaml' >/dev/null 2>&1; then
    echo "Python dependencies already installed; skipping downloads."
else
    echo "Installing the Python dependencies..."
    "$P4_PYTHON" -m pip install --disable-pip-version-check -r project4/requirements.txt
fi
node_key="$("$P4_PYTHON" -c 'import hashlib,sys; from pathlib import Path; print(hashlib.sha256(Path("frontend/package.json").read_bytes()+Path("frontend/package-lock.json").read_bytes()+sys.argv[1].encode()+sys.argv[2].encode()).hexdigest())' "$(node --version)" "$(npm --version)")"
node_marker="frontend/node_modules/.project4-dependencies"
# npm's installed-lock file identifies the actual installed versions. Optional
# dependencies for other operating systems are not present and need not be installed.
node_lock_matches() {
    "$P4_PYTHON" -c 'import json,sys; from pathlib import Path; expected=json.loads(Path("frontend/package-lock.json").read_text())["packages"]; installed=json.loads(Path("frontend/node_modules/.package-lock.json").read_text())["packages"]; sys.exit(not installed or not all(name in expected and all(info.get(k)==expected[name].get(k) for k in ("version","integrity","resolved")) for name,info in installed.items() if name))' >/dev/null 2>&1
}
if [[ -f frontend/node_modules/vite/bin/vite.js ]] &&
   { [[ -f "$node_marker" && "$(cat "$node_marker")" == "$node_key" ]] || { [[ ! -f "$node_marker" ]] && node_lock_matches; }; } &&
   (cd frontend && npm ls --all >/dev/null 2>&1); then
    echo "Frontend dependencies already installed; skipping downloads."
else
    echo "Installing the frontend dependencies..."
    (cd frontend && npm ci --prefer-offline --no-audit --no-fund)
fi
printf '%s\n' "$node_key" >"$node_marker"
echo "Preparation complete. Start 01_configuration_server.sh next."
