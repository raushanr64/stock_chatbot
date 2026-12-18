"""Stockology support chatbot backend: Claude Haiku + RAG + ticket classifier.
Run:  uvicorn app:app --reload --port 8000   then open http://localhost:8000
"""
import json
import logging
import os
import pathlib
import random
import re
import string
import threading
import time
import urllib.request
from collections import defaultdict, deque
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import prompts
from retrieval import BM25, load_kb

load_dotenv()
log = logging.getLogger("stockology")
logging.basicConfig(level=logging.INFO)

BASE = pathlib.Path(__file__).parent
MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")
HINDI_STYLE = os.getenv("HINDI_STYLE", "devanagari")
SHOW_PERSONAL = os.getenv("SHOW_PERSONAL_NUMBERS", "false").lower() == "true"
TICKET_WEBHOOK = os.getenv("TICKET_WEBHOOK", "").strip()
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
TICKET_FILE = BASE / "tickets.jsonl"

# ---------------------------------------------------------------- knowledge base
CHUNKS = load_kb(BASE / "kb")
INDEX = BM25(CHUNKS)
CHUNK_BY_ID = {c.id: c for c in CHUNKS}
log.info("Loaded %d KB chunks", len(CHUNKS))

# ---------------------------------------------------------------- LLM wrapper
_client = None


def ask_llm(system: str, user: str, max_tokens: int = 700) -> str:
    """One Claude call. Kept tiny so tests can monkeypatch it."""
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    r = _client.messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in r.content if b.type == "text")


def parse_json(text: str) -> dict:
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b == -1:
        return {}
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return {}


# ---------------------------------------------------------------- guardrails
URGENT_RE = re.compile(
    r"fraud|hacked|\bhack\b|unauthori[sz]ed|\bnot me\b|\bscam\b|money deducted|amount deducted|paisa kat|paise kat|"
    r"paisa deduct|chori|emergency|urgent|position stuck|cheated|dhokha|धोखा|हैक|फ्रॉड|चोरी|पैसे कट|पैसा कट|अर्जेंट",
    re.I)
PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.I)
AADHAAR_RE = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
OTP_RE = re.compile(r"(?i)(otp|pin|password|passcode)(\D{0,12})(\d{4,8})")


def mask_pii(text: str):
    found = []
    if PAN_RE.search(text):
        found.append("PAN")
        text = PAN_RE.sub("[PAN removed]", text)
    if AADHAAR_RE.search(text):
        found.append("Aadhaar")
        text = AADHAAR_RE.sub("[ID number removed]", text)
    if OTP_RE.search(text):
        found.append("OTP/PIN")
        text = OTP_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[removed]", text)
    return text, found


PII_NOTICE = {
    "en": "For your safety I removed sensitive details (PAN / ID / OTP) from your message. Please never share these in chat.",
    "hi": "आपकी सुरक्षा के लिए मैंने आपके संदेश से संवेदनशील जानकारी (PAN / ID / OTP) हटा दी है। कृपया इन्हें चैट में कभी साझा न करें।",
}

# ---------------------------------------------------------------- sessions + rate limit
SESSIONS: dict = {}
SESS_LOCK = threading.Lock()
HITS = defaultdict(deque)


def get_session(sid: str) -> dict:
    with SESS_LOCK:
        if len(SESSIONS) > 5000:  # crude eviction: drop the oldest 1000
            for k in list(SESSIONS)[:1000]:
                SESSIONS.pop(k, None)
        return SESSIONS.setdefault(sid, {"turns": deque(maxlen=10), "transcript": []})


def rate_limit(request: Request, limit=20, window=60):
    ip = request.client.host if request.client else "unknown"
    q, now = HITS[(ip, request.url.path)], time.time()  # separate counter per endpoint
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many messages, please slow down.")
    q.append(now)


def in_hours() -> bool:
    d = datetime.now(ZoneInfo("Asia/Kolkata"))
    m, wd = d.hour * 60 + d.minute, d.weekday()  # Mon=0
    if wd <= 4:
        return 510 <= m < 1140
    if wd == 5:
        return 600 <= m < 1020
    return False


# ---------------------------------------------------------------- API
app = FastAPI(title="Stockology Support Bot")
if ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["POST", "GET"], allow_headers=["*"])


class ChatReq(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=500)
    lang: str = "en"


class TicketReq(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    name: str = Field(min_length=1, max_length=60)
    phone: str
    category: str = "Other"
    priority: str = "Normal"
    summary: str = ""
    lang: str = "en"


def lang_rule(lang: str) -> str:
    if lang == "hi":
        return prompts.LANG_RULES["hi_hinglish" if HINDI_STYLE == "hinglish" else "hi_devanagari"]
    return prompts.LANG_RULES["en"]


def L(key: str, lang: str) -> str:
    return prompts.CANNED[key]["hi" if lang == "hi" else "en"]


def history_text(sess) -> str:
    return "\n".join(f"{r}: {t}" for r, t in list(sess["turns"])[-6:])


def respond(sess, reply, action, lang, category="Other", priority="Normal", summary="", sources=None, notice=""):
    sess["turns"].append(("bot", reply))
    sess["transcript"].append({"who": "bot", "text": reply[:600], "at": datetime.utcnow().isoformat()})
    return {"reply": (notice + "\n\n" if notice else "") + reply, "action": action, "category": category,
            "priority": priority, "summary": summary, "sources": sources or []}


@app.post("/chat")
def chat(req: ChatReq, request: Request):
    rate_limit(request)
    return handle_chat(req.session_id, req.message, req.lang)


def handle_chat(session_id: str, message: str, lang_in: str = "en") -> dict:
    """Whole bot pipeline. Used by the FastAPI endpoint AND by streamlit_app.py."""
    lang = "hi" if lang_in == "hi" else "en"
    raw = message.strip()[:500]
    msg, pii = mask_pii(raw)
    notice = PII_NOTICE[lang] if pii else ""
    sess = get_session(session_id)
    sess["turns"].append(("customer", msg))
    sess["transcript"].append({"who": "user", "text": msg, "at": datetime.utcnow().isoformat()})
    log.info("chat sid=%s msg=%r", session_id[:6], msg[:80])  # masked text only

    # 1) deterministic safety net: urgent words skip self-help entirely
    if URGENT_RE.search(raw):
        return respond(sess, L("urgent", lang), "escalate", lang, "Urgent", "High", msg, notice=notice)

    try:
        # 2) classify (Haiku)
        c = parse_json(ask_llm(prompts.CLASSIFY_SYSTEM,
                               f"Conversation so far:\n{history_text(sess)}\n\nLATEST customer message:\n<customer_message>{msg}</customer_message>",
                               max_tokens=250))
        intent = c.get("intent", "faq")
        category = c.get("category", "Other")
        priority = "High" if c.get("priority") == "High" else "Normal"
        summary = (c.get("summary") or msg)[:200]
        query = c.get("search_query") or msg

        if intent == "urgent":
            return respond(sess, L("urgent", lang), "escalate", lang, category, "High", summary, notice=notice)
        if intent == "callback":
            return respond(sess, L("callback", lang), "escalate", lang, "Callback request", "Normal", summary, notice=notice)
        if intent == "advice":
            return respond(sess, L("advice", lang), "answer", lang, category, priority, summary, notice=notice)
        if intent == "smalltalk":
            return respond(sess, L("smalltalk", lang), "answer", lang, category, priority, summary, notice=notice)

        # 3) retrieve (RAG)
        hits = INDEX.search(f"{query} {msg}", k=4)
        if not hits:
            if intent == "issue":
                return respond(sess, L("new_issue", lang), "escalate", lang, category, priority, summary, notice=notice)
            return respond(sess, L("no_answer", lang), "offer_agent", lang, category, priority, summary, notice=notice)

        context = "\n\n".join(f'<context id="{ch.id}">\n{ch.text}\n</context>' for _, ch in hits)
        system = prompts.ANSWER_SYSTEM.format(
            personal_numbers_rule=prompts.PERSONAL_RULE_YES if SHOW_PERSONAL else prompts.PERSONAL_RULE_NO,
            lang_rule=lang_rule(lang))
        a = parse_json(ask_llm(system,
                               f"{context}\n\nConversation so far:\n{history_text(sess)}\n\n"
                               f"Customer's latest message:\n<customer_message>{msg}</customer_message>",
                               max_tokens=600))

        # 4) not answerable from the KB -> never guess
        if not a.get("answered") or not str(a.get("reply", "")).strip():
            if intent == "issue":
                return respond(sess, L("new_issue", lang), "escalate", lang, category, priority, summary, notice=notice)
            return respond(sess, L("no_answer", lang), "offer_agent", lang, category, priority, summary, notice=notice)

        used = [CHUNK_BY_ID[i] for i in a.get("sources", []) if i in CHUNK_BY_ID] or [h[1] for h in hits[:1]]
        seen, sources = set(), []
        for ch in used:
            if ch.url and ch.url not in seen:
                seen.add(ch.url)
                sources.append({"title": ch.title.split(" - ")[0], "url": ch.url})
        action = "solution_check" if (intent == "issue" and a.get("is_fix")) else "answer"
        return respond(sess, str(a["reply"]).strip(), action, lang, category, priority, summary, sources[:2], notice)

    except Exception:  # API down, bad key, etc.: fail safe to a human
        log.exception("chat failed")
        return respond(sess, L("error", lang), "escalate", lang, "Other", "Normal", msg)


def new_ticket_id() -> str:
    d = datetime.now(ZoneInfo("Asia/Kolkata"))
    return f"SK{d:%y%m%d}-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=4))


def post_webhook(payload: dict):
    try:
        req = urllib.request.Request(TICKET_WEBHOOK, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=8).read()
    except Exception:
        log.exception("ticket webhook failed")


@app.post("/ticket")
def ticket(req: TicketReq, request: Request):
    rate_limit(request, limit=5, window=60)
    try:
        return create_ticket(req.session_id, req.name, req.phone, req.category, req.priority, req.summary, req.lang)
    except ValueError:
        raise HTTPException(422, "Invalid mobile number")


def create_ticket(session_id, name, phone, category="Other", priority="Normal", summary="", lang="en") -> dict:
    phone = re.sub(r"\D", "", phone)
    if not re.fullmatch(r"[6-9]\d{9}", phone):
        raise ValueError("Invalid mobile number")
    sess = get_session(session_id)
    t = {"ticketId": new_ticket_id(), "status": "open", "category": category[:40],
         "priority": "High" if priority == "High" else "Normal", "summary": summary[:300],
         "name": name.strip()[:60], "phone": phone, "language": lang, "channel": "web-chatbot",
         "createdAt": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(), "transcript": sess["transcript"][-30:]}
    with SESS_LOCK, open(TICKET_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
    if TICKET_WEBHOOK:
        threading.Thread(target=post_webhook, args=(t,), daemon=True).start()
    log.info("ticket %s category=%s priority=%s", t["ticketId"], t["category"], t["priority"])
    return {"ticketId": t["ticketId"], "category": t["category"], "priority": t["priority"], "inHours": in_hours()}


def read_tickets() -> list:
    if not TICKET_FILE.exists():
        return []
    return [json.loads(l) for l in TICKET_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]


@app.get("/health")
def health():
    return {"ok": True, "model": MODEL, "kbChunks": len(CHUNKS)}


# serve the demo widget at http://localhost:8000/  (must be mounted last)
app.mount("/", StaticFiles(directory=str(BASE / "widget"), html=True), name="widget")
