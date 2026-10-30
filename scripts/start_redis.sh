#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REDIS_BIN="$ROOT/.local-tools/redis-env/bin/redis-server"
REDIS_CLI="$ROOT/.local-tools/redis-env/bin/redis-cli"
DIR="$ROOT/backend/instance/redis"

if [[ ! -x "$REDIS_BIN" || ! -x "$REDIS_CLI" ]]; then
    echo "Redis binaries not found in $ROOT/.local-tools/redis-env/bin" >&2
    exit 1
fi

mkdir -p "$DIR"

if "$REDIS_CLI" -h 127.0.0.1 -p 6379 ping >/dev/null 2>&1; then
    echo "Redis is already running on 127.0.0.1:6379"
    exit 0
fi

"$REDIS_BIN" \
    --port 6379 \
    --bind 127.0.0.1 \
    --dir "$DIR" \
    --daemonize yes \
    --pidfile "$DIR/redis.pid" \
    --logfile "$DIR/redis.log" \
    --dbfilename emp-cache.rdb

"$REDIS_CLI" -h 127.0.0.1 -p 6379 ping
