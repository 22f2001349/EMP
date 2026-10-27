#!/bin/bash
set -euo pipefail
ROOT="/Users/srajeev/Desktop/MAD2_Quiz_Master_V2"
REDIS_BIN="$ROOT/.local-tools/redis-env/bin/redis-server"
DIR="$ROOT/backend/instance/redis"
mkdir -p "$DIR"
"$REDIS_BIN" --port 6379 --bind 127.0.0.1 --dir "$DIR" --daemonize yes --pidfile "$DIR/redis.pid" --logfile "$DIR/redis.log" --dbfilename emp-cache.rdb
"$ROOT/.local-tools/redis-env/bin/redis-cli" ping
