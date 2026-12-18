# Stockology support bot - demo (Claude Haiku + RAG + ticket classifier)

## Kya hai
- `widget/index.html`  - chat widget (Hindi/English chooser, ticket form)
- `app.py`             - FastAPI backend: guardrails -> classifier (Haiku) -> retrieval (RAG) -> answer (Haiku) -> ticket
- `kb/`                - knowledge base (website content). Isme files badlo/jodo, server restart karo.
- `tickets.jsonl`      - har ticket yahan save hota hai (demo). Production mein helpdesk/Sheet webhook.
- `tests/`             - `test_flow.py` (bina API key ke), `ask_live.py` (asli Haiku se)

## Chalane ke steps (Windows)
1. Python 3.10+ install karein (python.org). Install karte waqt "Add to PATH" tick karein.
2. Is folder mein terminal kholein:
       python -m venv venv
       venv\Scripts\activate
       pip install -r requirements.txt
   (Mac/Linux: `source venv/bin/activate`)
3. `.env.example` ko copy karke `.env` naam dein, aur `ANTHROPIC_API_KEY=` mein apni key daalein.
4. Server chalayein:
       uvicorn app:app --port 8000
5. Browser mein kholein: http://localhost:8000   -> green chat button dabayein.
6. (Optional) alag terminal mein `python tests/ask_live.py` se 12 sawal ek saath test karein.

## Kaise kaam karta hai
1. Message aata hai -> PAN/Aadhaar/OTP hata diye jaate hain (LLM tak nahi jaate).
2. "fraud, hacked, paise kat gaye, urgent" jaise words -> seedha agent (LLM ke bina).
3. Haiku message ko classify karta hai: faq / issue / urgent / advice / callback / smalltalk + category + priority.
4. advice -> fixed "tips nahi de sakta" reply. callback/urgent -> ticket form.
5. faq/issue -> `kb/` se top 4 chunks (BM25) nikalte hain -> Haiku sirf unhi se jawab deta hai, source ke saath.
6. KB mein jawab na ho -> bot guess nahi karta: issue ho to ticket+agent, sawal ho to "agent se jodun?".
7. Fix mila ho to "solve hua?" poochta hai. Nahi -> ticket + agent.

## Real website par lagane se pehle (zaroori)
- Backend kisi server par deploy karein (HTTPS). Widget ko API address batayein:
      <script>window.STOCKOLOGY_API = "https://api.yourdomain.com";</script>   (widget script se pehle)
  aur `.env` mein `ALLOWED_ORIGINS` mein website ka domain daalein.
- API key sirf server ke `.env`/secret manager mein rahe, website code mein kabhi nahi.
- `kb/12_support_faq_TEMPLATE.md` support team se bharwa kar `.md` mein rename karein (aur `12_` prefix hatayein) - tab ye KB mein aa jayegi.
- `00_README_read_first.md` ki contradictions company se clear karwayein.
- `TICKET_WEBHOOK` mein Sheet/Zoho/Freshdesk ka URL daalein.
- Production mein in-memory sessions/rate-limit ki jagah Redis, aur BM25 ki jagah multilingual embeddings + vector DB (retrieval.py ka `search()` interface same rakhein).
- Compliance review, DPDP consent line (ticket form ke paas), aur "AI assistant" disclosure.
