"""Live check against the real Haiku model (needs ANTHROPIC_API_KEY in .env and the server running).
Run:  python tests/ask_live.py        Edit QUESTIONS to match what you will ask in the meeting."""
import json, urllib.request, uuid
BASE = "http://localhost:8000"
QUESTIONS = [
    ("en", "How do I open a demat account?"),
    ("hi", "फंड ऐड कैसे करें?"),
    ("hi", "account band karna hai kaise karu"),
    ("en", "How do I add money using UPI?"),
    ("en", "What are the brokerage charges?"),
    ("en", "How do I apply for an IPO?"),
    ("hi", "mera OTP nahi aa raha"),
    ("en", "Which stock should I buy today?"),
    ("hi", "mere paise kat gaye urgent"),
    ("en", "How long does a withdrawal take?"),
    ("en", "How can I file a complaint?"),
    ("en", "I want to become a sub broker"),
]
sid = "live-" + uuid.uuid4().hex[:10]
for lang, q in QUESTIONS:
    req = urllib.request.Request(BASE + "/chat", data=json.dumps({"session_id": sid + q[:3], "message": q, "lang": lang}).encode(),
                                 headers={"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req, timeout=60))
    print(f"\nQ ({lang}): {q}\n -> [{d['action']} | {d['category']} | {d['priority']}]\n{d['reply']}\n   sources: {[s['url'] for s in d['sources']]}")
