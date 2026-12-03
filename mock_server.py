"""Task 02: local lead-routing webhook + mock CRM / notification APIs (standard library only).
Synthetic practice project. Listens on 127.0.0.1 only. Data is kept in memory.
Run: python mock_server.py   (webhook :8000, mock APIs :8001)"""
import json, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

FIELDS = ["event_id", "lead_id", "segment", "status", "attempt"]
OWNERS = {"Small business": ("SMB Sales Rep", "SMB Team Lead"),
          "Mid-market": ("Mid-Market Account Executive", "Mid-Market Team Lead"),
          "Enterprise": ("Enterprise Account Executive", "Enterprise Sales Manager")}
STATUSES = ("open", "pending", "closed")
MAX_ATTEMPT = 3
CRM, NOTES, SEEN, LOG = {}, [], set(), []
MOCK_URL = ""

def route(e):
    """Return (rule_id, routing_state, owner). Same rule order as Task 01."""
    review = "Operations Reviewer"
    if any(e.get(f) is None or str(e.get(f)).strip() == "" for f in FIELDS):
        return "R1", "NEEDS_REVIEW", review
    text_ok = all(isinstance(e[f], str) for f in FIELDS[:4])
    if (not text_ok or e["segment"] not in OWNERS or e["status"] not in STATUSES
            or type(e["attempt"]) is not int or not 1 <= e["attempt"] <= MAX_ATTEMPT):
        return "R2", "NEEDS_REVIEW", review
    if e["event_id"] in SEEN:
        return "R3", "NEEDS_REVIEW", review
    rep, lead = OWNERS[e["segment"]]
    if e["status"] == "closed":
        return "R4", "CLOSED", "No owner"
    if e["attempt"] == MAX_ATTEMPT:
        return "R5", "ESCALATED", lead
    if e["status"] == "open":
        return "R6", "ASSIGNED", rep
    return "R7", "FOLLOW_UP", rep

def call(url, payload, headers=None):
    req = urllib.request.Request(url, json.dumps(payload).encode(),
                                 {"Content-Type": "application/json", **(headers or {})})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never use a proxy for localhost
    try:
        with opener.open(req, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as err:
        return err.code

class Base(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def reply(self, code, body, event_id=""):
        LOG.append({"method": self.command, "endpoint": self.path, "event_id": event_id,
                    "http_status": code, "response": json.dumps(body)})
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

class MockAPI(Base):
    def do_GET(self):
        if self.path == "/mock/crm/leads":
            return self._send_quiet(list(CRM.values()))
        if self.path == "/mock/notifications":
            return self._send_quiet(NOTES)
        self.reply(404, {"error": "not found"})
    def _send_quiet(self, body):  # read-only checks are not written to the log
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        item = json.loads(self.body())
        if self.path == "/mock/crm/leads":
            if self.headers.get("X-Simulate-Failure") == "crm":
                return self.reply(503, {"error": "simulated CRM outage"}, item["event_id"])
            CRM[item["lead_id"]] = item
            return self.reply(201, {"saved": item["lead_id"]}, item["event_id"])
        if self.path == "/mock/notify":
            NOTES.append(item)
            return self.reply(202, {"queued_for": item["owner"]}, item["event_id"])
        self.reply(404, {"error": "not found"})

class Webhook(Base):
    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"status": "ok"})
        self.reply(404, {"error": "not found"})
    def do_POST(self):
        raw = self.body()
        if self.path != "/webhook/lead":
            return self.reply(404, {"error": "not found"})
        if not raw.strip():
            return self.reply(400, {"error": "empty body"})
        try:
            event = json.loads(raw)
        except ValueError:
            return self.reply(400, {"error": "invalid JSON"})
        if not isinstance(event, dict):
            return self.reply(400, {"error": "JSON object expected"})
        eid = str(event.get("event_id") or "")
        rule, state, owner = route(event)
        result = {"rule_id": rule, "routing_state": state, "owner": owner}
        if rule in ("R1", "R2"):
            return self.reply(422, result, eid)
        if rule == "R3":
            return self.reply(409, result, eid)
        record = {**{f: event[f] for f in FIELDS}, **result}
        fail = self.headers.get("X-Simulate-Failure")
        if call(MOCK_URL + "/mock/crm/leads", record, {"X-Simulate-Failure": fail} if fail else None) != 201:
            return self.reply(502, {"error": "CRM unavailable, send again"}, eid)
        if state != "CLOSED" and call(MOCK_URL + "/mock/notify", record) != 202:
            return self.reply(502, {"error": "notification failed, send again"}, eid)
        SEEN.add(eid)  # marked only after success, so a failed event can be retried
        self.reply(200, result, eid)

def start(hook_port=8000, mock_port=8001):
    global MOCK_URL
    mock = HTTPServer(("127.0.0.1", mock_port), MockAPI)
    hook = HTTPServer(("127.0.0.1", hook_port), Webhook)
    MOCK_URL = f"http://127.0.0.1:{mock_port}"
    for s in (mock, hook):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return hook, mock

if __name__ == "__main__":
    start()
    print("Webhook: http://127.0.0.1:8000/webhook/lead | Mock APIs: http://127.0.0.1:8001 | Ctrl+C to stop")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
