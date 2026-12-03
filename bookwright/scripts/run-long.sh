#!/usr/bin/env bash
# Start a long step (a make.py tier, a release gate) detached, then look at it later.
#
# A person or an agent gets one shell call at a time, and a 10-minute gate does not fit
# in one. Wrapping it in `timeout` hides which step is slow and kills the run halfway;
# sleeping in a loop keeps a turn open for nothing. This wrapper starts the step with its
# own log and pid file and returns immediately, so the next look is one cheap call.
#
#   scripts/run-long.sh start <label> -- <command...>
#   scripts/run-long.sh status [<label>]
#   scripts/run-long.sh stop <label>
set -uo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
runs="$root/logs/run"
mkdir -p "$runs"

action="${1:-status}"
shift || true
case "$action" in
  start)
    label="${1:-run}"; shift || true
    [ "${1:-}" = "--" ] && shift
    log="$runs/$label.log"; pidfile="$runs/$label.pid"
    : > "$log"
    ( cd "$root/.." && "$@" >> "$log" 2>&1; echo "exit=$?" >> "$log" ) &
    echo $! > "$pidfile"
    echo "started $label (pid $(cat "$pidfile")) -> ${log#$root/}"
    ;;
  status)
    label="${1:-}"
    for log in "$runs"/*.log; do
      [ -e "$log" ] || continue
      name="$(basename "$log" .log)"
      [ -n "$label" ] && [ "$name" != "$label" ] && continue
      pidfile="$runs/$name.pid"
      pid="$(cat "$pidfile" 2>/dev/null || echo '')"
      if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then state="running"; else state="finished"; fi
      last="$(grep -E '^(exit=|✅|❌|FAILED:)' "$log" | tail -1)"
      echo "$name  $state  ${last:-no verdict yet}"
    done
    ;;
  stop)
    label="${1:?label}"
    pid="$(cat "$runs/$label.pid" 2>/dev/null || echo '')"
    [ -n "$pid" ] && kill "$pid" 2>/dev/null && echo "stopped $label"
    ;;
  *)
    echo "usage: run-long.sh start <label> -- <command...> | status [label] | stop <label>" >&2
    exit 2
    ;;
esac
