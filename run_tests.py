"""Sends the 24 practice records and the test cases to the local webhook.
Run: python run_tests.py   (starts the servers itself; do not run mock_server.py at the same time)"""
import csv, json, urllib.request, urllib.error
import mock_server as m

HOOK, MOCK = "http://127.0.0.1:8000", "http://127.0.0.1:8001"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def send(raw, path="/webhook/lead", headers=None):
    req = urllib.request.Request(HOOK + path, raw, {"Content-Type": "application/json", **(headers or {})}, method="POST")
    try:
        with opener.open(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as err:
        return err.code, json.load(err)

def count(path):
    with opener.open(MOCK + path, timeout=5) as r:
        return len(json.load(r))

def ev(i, **change):  # synthetic test event
    e = {"event_id": f"TEST-{i}", "lead_id": f"LEAD-{i}", "segment": "Enterprise", "status": "open", "attempt": 1}
    e.update(change)
    return json.dumps(e).encode()

def observe(raw, path="/webhook/lead", headers=None):
    c, n = count("/mock/crm/leads"), count("/mock/notifications")
    code, body = send(raw, path, headers)
    text = f"HTTP {code} | {body.get('rule_id', '-')} | {body.get('routing_state', '-')}"
    text += f" | CRM +{count('/mock/crm/leads') - c} | notify +{count('/mock/notifications') - n}"
    return text, code, body

m.start()
batch = []
with open("practice-data.csv", newline="") as f:
    for row in csv.DictReader(f):
        if row["attempt"].isdigit():       # CSV text to number; blank or bad values are sent unchanged
            row["attempt"] = int(row["attempt"])
        code, body = send(json.dumps(row).encode())
        batch.append({**row, "http_status": code, **body})
batch_crm, batch_notes = count("/mock/crm/leads"), count("/mock/notifications")

#  id, name, request body, path, headers, expected (written before the run)
cases = [
 ("T01", "Normal input", ev("01"), None, None, "HTTP 200 | R6 | ASSIGNED | CRM +1 | notify +1"),
 ("T02", "Missing input (segment blank)", ev("02", segment=""), None, None, "HTTP 422 | R1 | NEEDS_REVIEW | CRM +0 | notify +0"),
 ("T03", "Constraint violation (attempt = 4)", ev("03", attempt=4), None, None, "HTTP 422 | R2 | NEEDS_REVIEW | CRM +0 | notify +0"),
 ("T04", "Empty request body", b"", None, None, "HTTP 400 | - | - | CRM +0 | notify +0"),
 ("T05", "Broken JSON", b'{"event_id":', None, None, "HTTP 400 | - | - | CRM +0 | notify +0"),
 ("T06", "Duplicate delivery (T01 sent again)", ev("01"), None, None, "HTTP 409 | R3 | NEEDS_REVIEW | CRM +0 | notify +0"),
 ("T07", "Closed lead: no notification", ev("07", status="closed"), None, None, "HTTP 200 | R4 | CLOSED | CRM +1 | notify +0"),
 ("T08", "Escalation at attempt 3", ev("08", status="pending", attempt=3), None, None, "HTTP 200 | R5 | ESCALATED | CRM +1 | notify +1"),
 ("T09", "CRM outage (simulated)", ev("09"), None, {"X-Simulate-Failure": "crm"}, "HTTP 502 | - | - | CRM +0 | notify +0"),
 ("T10", "Retry after outage", ev("09"), None, None, "HTTP 200 | R6 | ASSIGNED | CRM +1 | notify +1"),
 ("T11", "Wrong endpoint", ev("11"), "/webhook/unknown", None, "HTTP 404 | - | - | CRM +0 | notify +0"),
]
tests = []
for tid, name, raw, path, headers, expected in cases:
    first = len(m.LOG) + 1
    observed, code, body = observe(raw, path or "/webhook/lead", headers)
    tests.append({"test_id": tid, "test_case": name, "expected": expected, "observed": observed,
                  "request": raw.decode(), "response": json.dumps(body),
                  "log_rows": f"{first}-{len(m.LOG)}"})
    print(f"{tid} {'PASS' if observed == expected else 'FAIL'}  {name}: {observed}")

print(f"Batch: {len(batch)} sent, {sum(b['http_status'] == 200 for b in batch)} accepted, CRM {batch_crm}, notifications {batch_notes}")
print(f"Tests passed: {sum(t['expected'] == t['observed'] for t in tests)} of {len(tests)}")
with open("results.json", "w") as f:
    json.dump({"batch": batch, "batch_crm": batch_crm, "batch_notes": batch_notes, "tests": tests, "log": m.LOG}, f, indent=1)
