#!/usr/bin/env bash
# Start the Arsis backend and frontend for development, on PostgreSQL (see
# docs/operations/sviluppo.md: the database must be migrated and provisioned).

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-4200}"
PROXY_FILE=""

if command -v py >/dev/null 2>&1; then
  PYTHON=(py -3.14)
elif command -v python3 >/dev/null 2>&1; then
  PYTHON=(python3)
else
  echo "Python 3.14 non trovato. Installarlo oppure rendere disponibile il comando 'py'." >&2
  exit 1
fi

for command in npm "${PYTHON[0]}"; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Comando richiesto non trovato: $command" >&2
    exit 1
  fi
done

if [[ ! -d "$ROOT_DIR/frontend/node_modules" ]]; then
  echo "Dipendenze frontend assenti. Eseguire: cd frontend && npm install" >&2
  exit 1
fi

if ! (
  cd "$ROOT_DIR/backend"
  "${PYTHON[@]}" -c "import uvicorn"
); then
  echo "Dipendenze backend assenti. Eseguire: cd backend && ${PYTHON[*]} -m pip install -e '.[dev]'" >&2
  exit 1
fi

port_is_in_use() {
  "${PYTHON[@]}" -c 'import socket,sys; sock=socket.socket(); sock.settimeout(.5); raise SystemExit(0 if sock.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 1)' "$1"
}

if port_is_in_use "$BACKEND_PORT"; then
  echo "La porta backend $BACKEND_PORT è già in uso. Impostare BACKEND_PORT a una porta libera." >&2
  exit 1
fi
if port_is_in_use "$FRONTEND_PORT"; then
  echo "La porta frontend $FRONTEND_PORT è già in uso. Impostare FRONTEND_PORT a una porta libera." >&2
  exit 1
fi

cleanup() {
  trap - EXIT INT TERM
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
  wait "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
  [[ -z "$PROXY_FILE" ]] || rm -f "$PROXY_FILE"
}
trap cleanup EXIT INT TERM

PROXY_FILE="$(mktemp "${TMPDIR:-/tmp}/arsis-proxy.XXXXXX.json")"
cat > "$PROXY_FILE" <<EOF
{
  "/api": { "target": "http://127.0.0.1:${BACKEND_PORT}", "secure": false },
  "/health": { "target": "http://127.0.0.1:${BACKEND_PORT}", "secure": false }
}
EOF

echo "Avvio backend:  http://localhost:${BACKEND_PORT}"
(
  cd "$ROOT_DIR/backend"
  exec "${PYTHON[@]}" -m uvicorn arsis.main:app --reload --port "$BACKEND_PORT"
) &
BACKEND_PID=$!

echo "Avvio frontend: http://localhost:${FRONTEND_PORT}"
(
  cd "$ROOT_DIR/frontend"
  exec npm start -- --port "$FRONTEND_PORT" --proxy-config "$PROXY_FILE"
) &
FRONTEND_PID=$!

wait -n "$BACKEND_PID" "$FRONTEND_PID"
exit $?
