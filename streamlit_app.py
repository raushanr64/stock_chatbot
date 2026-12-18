"""Streamlit front-end for the Stockology support bot (same brain as app.py: Haiku + RAG + tickets).
Local:   streamlit run streamlit_app.py
Cloud:   share.streamlit.io -> main file = streamlit_app.py, put secrets in App settings -> Secrets."""
import os
import uuid

import streamlit as st

st.set_page_config(page_title="Stockology Assistant", page_icon="📈", layout="centered")

# ---- secrets -> environment (must run BEFORE importing app, which reads the env) ----
def _secret(name, default=""):
    try:
        return str(st.secrets[name])
    except Exception:
        return os.getenv(name, default)

for _k in ("ANTHROPIC_API_KEY", "CLAUDE_MODEL", "HINDI_STYLE", "TICKET_WEBHOOK", "SHOW_PERSONAL_NUMBERS"):
    _v = _secret(_k)
    if _v:
        os.environ[_k] = _v

import app as core  # noqa: E402  (our FastAPI module; we only use its functions)

PASSCODE, ADMIN_PASS = _secret("APP_PASSCODE"), _secret("APP_ADMIN_PASSWORD")
MAX_MSGS = 40  # per chat session, protects your API budget

TXT = {
    "en": {
        "welcome": "Hi! I'm the Stockology AI assistant. Ask me about opening an account, services, IPOs, the app, funds, or any problem you're facing.",
        "ph": "Type your question...", "name": "Your name", "phone": "Mobile number (10 digits)", "submit": "Create ticket",
        "badphone": "Please enter a valid 10-digit mobile number.", "src": "Source",
        "solved": "Yes, solved", "unsolved": "No, talk to an agent", "ask": "Did this solve your problem?",
        "unsolved_msg": "Sorry that didn't help. Let me connect you with an agent. Please share your details.",
        "thanks": "Glad it's sorted! Anything else I can help with?", "callback": "Request callback",
        "done": "Ticket **{id}** created.  \nCategory: {cat} | Priority: {pri}  \n",
        "open": "An agent has been alerted and will call you shortly.",
        "closed": "Our office is closed right now. An agent will call you when we reopen (Mon-Fri 8:30 am-7 pm, Sat 10 am-5 pm).",
        "limit": "This demo chat has reached its message limit. Please start a new chat or call 07314258021.",
        "form_title": "Share your details to create a ticket",
        "disc": "AI assistant: gives general information only, not investment advice. Investments in securities markets are subject to market risk.",
        "new": "New chat", "quick": ["How do I open a demat account?", "What are the brokerage charges?", "How do I add funds?", "How can I contact you?"],
    },
    "hi": {
        "welcome": "नमस्ते! मैं Stockology का AI असिस्टेंट हूँ। अकाउंट खोलने, सर्विसेज़, IPO, ऐप, फंड या किसी भी समस्या के बारे में पूछिए।",
        "ph": "अपना सवाल लिखिए...", "name": "आपका नाम", "phone": "मोबाइल नंबर (10 अंक)", "submit": "टिकट बनाएँ",
        "badphone": "कृपया सही 10 अंकों का मोबाइल नंबर दें।", "src": "स्रोत",
        "solved": "हाँ, हल हो गया", "unsolved": "नहीं, एजेंट से बात करें", "ask": "क्या इससे आपकी समस्या हल हुई?",
        "unsolved_msg": "खेद है कि इससे मदद नहीं मिली। मैं आपको एजेंट से जोड़ता हूँ। कृपया अपनी जानकारी दें।",
        "thanks": "बढ़िया, समस्या हल हो गई! कुछ और मदद चाहिए?", "callback": "कॉलबैक चाहिए",
        "done": "टिकट **{id}** बन गया है।  \nकैटेगरी: {cat} | प्रायोरिटी: {pri}  \n",
        "open": "एजेंट को अलर्ट भेज दिया गया है, वे जल्दी आपको कॉल करेंगे।",
        "closed": "अभी ऑफिस बंद है। खुलते ही एजेंट आपको कॉल करेंगे (सोम-शुक्र सुबह 8:30 से शाम 7, शनिवार सुबह 10 से शाम 5)।",
        "limit": "इस डेमो चैट की मैसेज सीमा पूरी हो गई है। कृपया नई चैट शुरू करें या 07314258021 पर कॉल करें।",
        "form_title": "टिकट बनाने के लिए अपनी जानकारी दें",
        "disc": "AI असिस्टेंट: सिर्फ सामान्य जानकारी देता है, निवेश सलाह नहीं। सिक्योरिटीज़ मार्केट में निवेश बाज़ार जोखिमों के अधीन है।",
        "new": "नई चैट", "quick": ["डीमैट अकाउंट कैसे खोलें?", "ब्रोकरेज चार्ज कितने हैं?", "फंड कैसे ऐड करें?", "आपसे संपर्क कैसे करें?"],
    },
}

ss = st.session_state
ss.setdefault("sid", "st" + uuid.uuid4().hex[:16])
ss.setdefault("lang", None)
ss.setdefault("msgs", [])
ss.setdefault("pending", None)
ss.setdefault("count", 0)
ss.setdefault("ok", not PASSCODE)


def t(key):
    return TXT[ss.lang or "en"][key]


def say(content, sources=None):
    ss.msgs.append({"role": "assistant", "content": content, "sources": sources or []})


def pick_lang(lang):
    ss.lang = lang
    say(TXT[lang]["welcome"])


def reset_chat():
    for k in ("sid", "lang", "msgs", "pending", "count"):
        ss.pop(k, None)


def queue(text):
    ss["queued"] = text


def on_radio():
    ss.lang = "hi" if ss["lang_radio"] == "हिन्दी" else "en"


def solved():
    ss.pending = None
    say(t("thanks"))


def unsolved(issue):
    ss.pending = {"type": "form", "issue": issue}
    say(t("unsolved_msg"))


def callback():
    ss.pending = {"type": "form", "issue": {"category": "Callback request", "priority": "Normal", "summary": "Customer asked for a callback"}}
    say("ज़रूर, कृपया अपना नाम और फोन नंबर बताइए।" if ss.lang == "hi" else "Sure, please share your name and phone number.")


def process(text):
    ss.msgs.append({"role": "user", "content": text})
    ss.pending = None
    if ss.count >= MAX_MSGS:
        say(t("limit"))
        return
    ss.count += 1
    with st.spinner("..."):
        d = core.handle_chat(ss.sid, text, ss.lang)
    issue = {"category": d["category"], "priority": d["priority"], "summary": d.get("summary") or text}
    reply = d["reply"] + (f"\n\n**{t('ask')}**" if d["action"] == "solution_check" else "")
    say(reply, d["sources"])
    if d["action"] == "escalate":
        ss.pending = {"type": "form", "issue": issue}
    elif d["action"] == "solution_check":
        ss.pending = {"type": "solved", "issue": issue}
    elif d["action"] == "offer_agent":
        ss.pending = {"type": "agent", "issue": issue}


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### 📈 Stockology Securities")
    st.caption(t("disc"))
    if ss.lang:
        st.radio("भाषा / Language", ["हिन्दी", "English"], index=0 if ss.lang == "hi" else 1,
                 key="lang_radio", on_change=on_radio, horizontal=True)
        st.button(t("new"), on_click=reset_chat)
    if ADMIN_PASS:
        with st.expander("Admin"):
            if st.text_input("Password", type="password", key="adm") == ADMIN_PASS:
                rows = core.read_tickets()
                st.caption(f"{len(rows)} ticket(s) (stored on this server; use TICKET_WEBHOOK for permanent storage)")
                st.dataframe([{k: r[k] for k in ("ticketId", "createdAt", "priority", "category", "name", "phone", "summary")} for r in rows][::-1])

# ------------------------------------------------------------------ passcode gate (optional)
if not ss.ok:
    code = st.text_input("Demo passcode", type="password")
    if code:
        if code == PASSCODE:
            ss.ok = True
            st.rerun()
        else:
            st.error("Wrong passcode")
    st.stop()

st.title("Stockology Assistant")

# ------------------------------------------------------------------ language choice first
if ss.lang is None:
    with st.chat_message("assistant"):
        st.write("नमस्ते! **Stockology Securities** में आपका स्वागत है।  \nWelcome to **Stockology Securities**!")
        st.write("कृपया अपनी भाषा चुनें। / Please choose your language.")
    c1, c2 = st.columns(2)
    c1.button("हिन्दी", use_container_width=True, on_click=pick_lang, args=("hi",))
    c2.button("English", use_container_width=True, on_click=pick_lang, args=("en",))
    st.stop()

# ------------------------------------------------------------------ handle input, then draw
typed = st.chat_input(t("ph"))
text = ss.pop("queued", None) or typed
if text:
    process(text)

for m in ss.msgs:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            st.caption(t("src") + ": " + " · ".join(f"[{s['title']}]({s['url']})" for s in m["sources"]))

if len(ss.msgs) == 1 and not ss.pending:  # first screen: quick questions
    for i, q in enumerate(t("quick")):
        st.button(q, key=f"q{i}", on_click=queue, args=(q,))

p = ss.pending
if p and p["type"] == "solved":
    c1, c2 = st.columns(2)
    c1.button(t("solved"), on_click=solved, use_container_width=True)
    c2.button(t("unsolved"), on_click=unsolved, args=(p["issue"],), use_container_width=True)
elif p and p["type"] == "agent":
    st.button(t("callback"), on_click=callback)
elif p and p["type"] == "form":
    with st.form("ticket_form"):
        st.markdown(f"**{t('form_title')}**")
        name = st.text_input(t("name"), max_chars=60)
        phone = st.text_input(t("phone"), max_chars=10)
        ok = st.form_submit_button(t("submit"))
    if ok:
        try:
            r = core.create_ticket(ss.sid, name or "Customer", phone, p["issue"]["category"], p["issue"]["priority"],
                                   p["issue"]["summary"], ss.lang)
        except ValueError:
            st.error(t("badphone"))
        else:
            say(t("done").format(id=r["ticketId"], cat=r["category"], pri=r["priority"]) + (t("open") if r["inHours"] else t("closed")))
            ss.pending = None
            st.rerun()
