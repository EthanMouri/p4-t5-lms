#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/_common.sh"
python_ready
check_free 5173
wait_for_url api-gateway http://127.0.0.1:8080/actuator/health
wait_for_url knowledge-assistant http://127.0.0.1:8087/health
cd frontend
[[ -f node_modules/vite/bin/vite.js ]] || fail "Run 00_prepare.sh first."
export VITE_USE_MOCK=false VITE_API_URL=/api
# Start the same Vite command as npm run dev, without leaving an npm parent process.
exec node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
