import json
import os
import tempfile
import threading
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": "\x60\x60\x60python\\nprint(6*7)\\n\x60\x60\x60"}}]}).encode())

f = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=f.serve_forever, daemon=True).start()
os.environ.update(AGENTOS_DATA=tempfile.mkdtemp(), MODEL_URL=f"http://127.0.0.1:{f.server_port}", PORT="8799")
import agentos as A
s = ThreadingHTTPServer(("127.0.0.1", 8799), A.H)
threading.Thread(target=s.serve_forever, daemon=True).start()

def post(path, data, headers=None):
    headers = {"X-AgentOS": "1"} if headers is None else headers
    req = urllib.request.Request("http://127.0.0.1:8799/" + path,
                                 json.dumps(data).encode(), headers)
    return json.load(urllib.request.urlopen(req))

try:
    post("generate", {}, {})
    raise SystemExit("FAIL: no header accepted")
except urllib.error.HTTPError as exc:
    assert exc.code == 403

r = post("generate", {"goal": "multiply", "risk": "security", "budget": 9000})
assert r["task"]["state"] == "pending" and r["task"]["gear"] == "max"
assert post("approve", {"sha": "wrong"})["error"]
r = post("approve", {"sha": r["task"]["sha"]})
print("run:", r["error"] or r["task"]["note"])
assert r["ok"]
with open(A.LEDGER, "a") as ledger:
    ledger.write('{"prev":"x","hash":"y"}\\n')
assert not A.verify()
print("tests passed")

# Bundle path: count existing bundles because the first real approval may
# already have created one. Stub only the second run's sandbox boundary.
A.sandbox = lambda code: "exit 0\\n42\\n"
A.sandbox_command = lambda: ["stub"]
A.canary.run = lambda sandbox, base: (True, "stub")
with open(A.LEDGER, "w"):
    pass
saved = os.path.join(A.DATA, "reproduce")
count = lambda: len(os.listdir(saved)) if os.path.isdir(saved) else 0
before = count()
r = post("generate", {"goal": "multiply", "risk": "reasoning", "budget": 4096})
r = post("approve", {"sha": r["task"]["sha"]})
assert not r["error"] and count() == before + 1, (r["error"], before, count())
print("bundle test passed")
