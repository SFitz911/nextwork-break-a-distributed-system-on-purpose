#!/usr/bin/env bash
# The whole CAP experiment against node.py, with a check after every step. Exits non-zero on the first surprise.
set -euo pipefail
DC=${DC:-docker compose}; DOCKER=${DOCKER:-docker}; H='Content-Type: application/json'
write() { curl -s -o /tmp/cap_last -w '%{http_code}' -X PUT "localhost:$1/kv/$2" -H "$H" -d "{\"value\":\"$3\"}"; }
read_() { curl -s "localhost:$1/kv/$2" | python3 -c 'import sys,json;print(json.load(sys.stdin).get("value","(none)"))'; }
expect() { [ "$2" = "$3" ] && echo "ok   $1: $2" || { echo "FAIL $1: got '$2', expected '$3'"; exit 1; }; }
cut_off() { $DOCKER network disconnect capnet "$1"; }
rejoin() { $DOCKER network connect capnet "$1"; sleep 1; }
trap '$DC down -t 1 >/dev/null 2>&1 || true' EXIT
$DC up --build -d >/dev/null 2>&1
for p in 5001 5002 5003; do for i in $(seq 30); do curl -sf localhost:$p/policy >/dev/null && break; sleep 1; done; done

echo "-- 1. all connected, CP"
expect "write fruit=apple on node1" "$(write 5001 fruit apple)" 200
for p in 5001 5002 5003; do expect "node :$p reads fruit" "$(read_ $p fruit)" apple; done

echo "-- 2. node3 cut off, CP refuses"
cut_off node3
expect "write town=Lima on node1" "$(write 5001 town Lima)" 503; cat /tmp/cap_last; echo
expect "node1 kept nothing for town" "$(read_ 5001 town)" "(none)"
expect "node2 kept nothing for town either" "$(read_ 5002 town)" "(none)"

echo "-- 3. switch to AP and split the cluster two ways"
rejoin node3
for p in 5001 5002 5003; do curl -s -X POST localhost:$p/policy -H "$H" -d '{"policy":"AP"}' >/dev/null; done
cut_off node3
expect "AP write owner=one on node1 (node3 cut off)" "$(write 5001 owner one)" 200; cat /tmp/cap_last; echo
rejoin node3; cut_off node1
expect "AP write owner=three on node3 (node1 cut off)" "$(write 5003 owner three)" 200; cat /tmp/cap_last; echo
rejoin node1
expect "node1 still says" "$(read_ 5001 owner)" one
expect "node3 says" "$(read_ 5003 owner)" three

echo "-- 4. heal: every node pulls from its peers, newest write wins"
for p in 5001 5002 5003; do curl -s -X POST localhost:$p/heal >/dev/null; done
for p in 5001 5002 5003; do expect "node :$p after heal" "$(read_ $p owner)" three; done
echo "EVERY CAP CHECK PASSED"
