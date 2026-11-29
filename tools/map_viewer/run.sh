#!/usr/bin/env bash
set -euo pipefail

ROOT=/mnt/disk1/devbox/jedborseth/map-viewer
PIDFILE="$ROOT/serve.pid"
SERVE="$ROOT/bin/serve.py"
LOG="$ROOT/log/serve.log"

case "${1:-}" in
  start)
    mkdir -p "$ROOT/bin" "$ROOT/requests" "$ROOT/requests/done" "$ROOT/results" "$ROOT/log"
    if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
      echo "already running (PID $(cat "$PIDFILE"))"
      exit 0
    fi
    DISPLAY=:10 setsid nohup python3 "$SERVE" >> "$LOG" 2>&1 &
    echo $! > "$PIDFILE"
    echo "started PID $!"
    ;;
  stop)
    if [ -f "$PIDFILE" ]; then
      PID=$(cat "$PIDFILE")
      if kill -0 "$PID" 2>/dev/null; then
        kill "$PID"
        echo "stopped $PID"
      fi
      rm -f "$PIDFILE"
    else
      echo "not running"
    fi
    ;;
  status)
    if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
      echo "running (PID $(cat "$PIDFILE"))"
    else
      echo "not running"
    fi
    ;;
  *)
    echo "usage: $0 start|stop|status" >&2
    exit 2
    ;;
esac
