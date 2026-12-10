#!/bin/bash
# usage: fbwait.sh NNN_title [max_minutes]  -> waits for outbox/NNN_title.result.md or .blocked.md, prints it
# set MAC=user@host of the render machine first (export MAC=...)
for i in $(seq 1 $(( ${2:-20} * 4 ))); do
  out=$(ssh -o BatchMode=yes "$MAC" "cat ~/freebuff_bridge/outbox/$1.result.md ~/freebuff_bridge/outbox/$1.blocked.md 2>/dev/null")
  [ -n "$out" ] && { echo "$out"; exit 0; }
  sleep 15
done
echo "TIMEOUT $1"; ssh "$MAC" 'ls ~/freebuff_bridge/inbox; cat ~/freebuff_bridge/outbox/HEARTBEAT.txt'
