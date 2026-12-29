#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/_common.sh"
python_ready
wait_for_url frontend http://127.0.0.1:5173/
wait_for_url knowledge-assistant http://127.0.0.1:8087/health
echo "Checking all six Project 3 microservices, real data, authentication and the gateway..."
bash scripts/verify-final-live.sh
for port in 8081 8082 8083 8084 8085 8086; do
    curl --fail --silent --show-error --max-time 15 "http://127.0.0.1:$port/actuator/health/localKafka" |
        grep -E '"status"[[:space:]]*:[[:space:]]*"UP"' >/dev/null || fail "Service on port $port cannot reach Kafka."
done
bash scripts/verify-local-kafka.sh
echo "Checking existing published lessons (first run may take a few minutes)..."
"$P4_PYTHON" "$P4_SCRIPTS/index_published_lessons.py"
echo "Testing the real chatbot via the frontend and gateway..."
"$P4_PYTHON" "$P4_SCRIPTS/verify_chatbot.py"
echo "PASS: Project 3 services, Kafka, frontend routing and Project 4 chatbot."
