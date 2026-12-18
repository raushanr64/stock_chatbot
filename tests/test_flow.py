"""Offline test: fakes the Claude call so you can verify routing/guardrails without an API key.
Run:  python -m pytest -q tests   (or)   python tests/test_flow.py"""
import json, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
os.environ.setdefault("ANTHROPIC_API_KEY", "test")
from fastapi.testclient import TestClient
import app as A

CLS = {  # what a fake classifier returns for each test message
    "how to close my account": {"intent": "faq", "category": "Account & KYC", "priority": "Normal", "search_query": "close account closure steps e-sign", "summary": "wants to close account"},
    "add money via upi": {"intent": "faq", "category": "Funds", "priority": "Normal", "search_query": "add funds UPI NEFT", "summary": "wants to add funds"},
    "which stock will double": {"intent": "advice", "category": "Other", "priority": "Normal", "search_query": "", "summary": "asks for stock tip"},
    "talk to a person": {"intent": "callback", "category": "Other", "priority": "Normal", "search_query": "", "summary": "wants a call"},
    "my chart is blank weird glitch": {"intent": "issue", "category": "App & Login", "priority": "Normal", "search_query": "chart blank glitch zzzz", "summary": "chart blank"},
    "withdrawal kitne din mein aata hai": {"intent": "faq", "category": "Funds", "priority": "Normal", "search_query": "withdrawal time fees", "summary": "withdrawal time"},
}

def fake_llm(system, user, max_tokens=700):
    if "triage step" in system:
        msg = user.split("<customer_message>")[-1].split("</customer_message>")[0]
        return json.dumps(CLS.get(msg, {"intent": "faq", "category": "Other", "priority": "Normal", "search_query": msg, "summary": msg}))
    ids = [p.split('"')[0] for p in user.split('<context id="')[1:]]
    if "withdrawal" in user.split("Customer's latest message")[-1]:  # simulate Haiku seeing the KB has no answer
        return json.dumps({"answered": False, "is_fix": False, "reply": "", "sources": []})
    return json.dumps({"answered": True, "is_fix": "closure" in user.lower(), "reply": "FAKE ANSWER from " + ids[0], "sources": ids[:1]})

A.ask_llm = fake_llm
c = TestClient(A.app)
SID = "testsession1234"

def chat(m, lang="en"):
    r = c.post("/chat", json={"session_id": SID, "message": m, "lang": lang}); assert r.status_code == 200, r.text
    d = r.json(); print(f"{m[:38]:40} -> {d['action']:15} {d['category']:16} {d['priority']:7} src={[s['url'][-22:] for s in d['sources']]}"); return d

assert c.get("/health").json()["kbChunks"] >= 15
d = chat("how to close my account");              assert d["action"] == "solution_check" or d["action"] == "answer"; assert d["sources"]
d = chat("add money via upi");                    assert d["action"] == "answer" and "fund-transfer" in d["sources"][0]["url"].lower()
d = chat("which stock will double");              assert d["action"] == "answer" and "can't give stock tips" in d["reply"]
d = chat("talk to a person");                     assert d["action"] == "escalate"
d = chat("my money was deducted urgent");         assert d["action"] == "escalate" and d["priority"] == "High"      # rule-based, no LLM
d = chat("my chart is blank weird glitch");       assert d["action"] == "escalate"                                    # nothing in KB -> new issue -> agent
d = chat("withdrawal kitne din mein aata hai");   assert d["action"] == "offer_agent"                                 # KB has no answer -> no guessing
d = chat("meri PAN ABCDE1234F hai help", "hi");   assert "PAN" in d["reply"]
t = c.post("/ticket", json={"session_id": SID, "name": "Test", "phone": "9876543210", "category": "Funds", "priority": "High", "summary": "x", "lang": "en"}).json()
assert t["ticketId"].startswith("SK"); print("ticket:", t)
assert c.post("/ticket", json={"session_id": SID, "name": "T", "phone": "12345", "lang": "en"}).status_code == 422
assert "ABCDE1234F" not in open(A.TICKET_FILE).read()
os.remove(A.TICKET_FILE)
print("ALL OK")
