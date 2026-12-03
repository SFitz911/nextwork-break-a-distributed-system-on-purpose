"""One node of a three-node key-value store, for watching the CAP trade-off happen (standard library only).

Each value carries the wall-clock time of the write that made it; when two versions meet, the later one wins.
policy CP: a write is only accepted if every peer took it first. policy AP: accept locally, tell peers if you can.

  GET  /kv/<key>        read a value          PUT /kv/<key> {"value": ...}   write
  GET  /policy          read CP/AP            POST /policy {"policy": "CP"|"AP"}
  POST /peer-write      a peer pushing a version to me
  GET  /dump            every key with its version time
  POST /heal            pull every peer's dump and keep the newest version of each key
"""
import json, os, re, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ME = os.environ.get("NODE_NAME", "node1")
PEERS = [p for p in os.environ.get("PEERS", "").split(",") if p]
state = {"policy": os.environ.get("MODE", "CP").upper(), "data": {}}   # data: key -> [value, written_at]


def keep_newest(key, value, written_at):
    have = state["data"].get(key)
    if have is None or written_at > have[1]:
        state["data"][key] = [value, written_at]
        return True
    return False


def call_peer(peer, path, body=None):
    req = urllib.request.Request(f"http://{peer}{path}", data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="GET" if body is None else "POST")
    with urllib.request.urlopen(req, timeout=2) as r:
        return json.load(r)


class Node(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def reply(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try: return json.loads(self.rfile.read(n) or b"{}")
        except ValueError: return {}

    def do_GET(self):
        if m := re.fullmatch(r"/kv/([\w.-]+)", self.path):
            have = state["data"].get(m[1])
            return self.reply(200, {"node": ME, "key": m[1], "value": have[0], "written_at": have[1]}) if have else self.reply(404, {"node": ME, "missing": m[1]})
        if self.path == "/policy": return self.reply(200, {"node": ME, "policy": state["policy"]})
        if self.path == "/dump": return self.reply(200, state["data"])
        self.reply(404, {"error": "no such path"})

    def do_PUT(self):
        m = re.fullmatch(r"/kv/([\w.-]+)", self.path)
        value = self.body().get("value")
        if not m or value is None: return self.reply(400, {"error": "PUT /kv/<key> with {\"value\": ...}"})
        key, at = m[1], time.time()
        if state["policy"] == "CP":
            # Consistency first: check every peer answers before anyone stores anything, and refuse if one doesn't.
            # (Without this first pass a peer could keep a write that this node then refuses. My first version did that.)
            down = []
            for peer in PEERS:
                try: call_peer(peer, "/policy")
                except (urllib.error.URLError, OSError): down.append(peer)
            if down: return self.reply(503, {"node": ME, "policy": "CP", "refused": key, "unreachable": down})
        reached, missed = [], []
        for peer in PEERS:
            try: call_peer(peer, "/peer-write", {"key": key, "value": value, "written_at": at}); reached.append(peer)
            except (urllib.error.URLError, OSError): missed.append(peer)
        keep_newest(key, value, at)
        self.reply(200, {"node": ME, "policy": state["policy"], "stored": key, "copied_to": reached, "not_copied_to": missed})

    def do_POST(self):
        b = self.body()
        if self.path == "/peer-write":
            return self.reply(200, {"node": ME, "kept": keep_newest(b["key"], b["value"], b["written_at"])})
        if self.path == "/policy":
            p = str(b.get("policy", "")).upper()
            if p not in ("CP", "AP"): return self.reply(400, {"error": "policy is CP or AP"})
            state["policy"] = p; return self.reply(200, {"node": ME, "policy": p})
        if self.path == "/heal":
            changed, unreachable = 0, []
            for peer in PEERS:
                try: theirs = call_peer(peer, "/dump")
                except (urllib.error.URLError, OSError): unreachable.append(peer); continue
                changed += sum(keep_newest(k, v, t) for k, (v, t) in theirs.items())
            return self.reply(200, {"node": ME, "changed": changed, "unreachable": unreachable})
        self.reply(404, {"error": "no such path"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 5000))), Node).serve_forever()
