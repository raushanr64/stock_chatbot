# Streamlit par deploy karna (step by step)

## A. Pehle apne laptop par chalakar dekhein
1. Folder mein (venv activate karke):  pip install -r requirements.txt
2. `.streamlit` folder ke andar `secrets.toml.example` ko copy karke `secrets.toml` naam dein, aur usme apni
   ANTHROPIC_API_KEY daalein.
3. Chalayein:  streamlit run streamlit_app.py     (browser khud khulega, ya http://localhost:8501)

## B. GitHub par code daalna
1. github.com par account banayein -> New repository -> naam: stockology-bot -> **Private** chunein.
2. Is folder ki saari files upload karein (Add file -> Upload files), ya git se push karein.
3. **Kabhi upload na karein:** `.env`, `.streamlit/secrets.toml`, `venv` folder. (`.gitignore` inhe rokta hai,
   lekin browser se upload karte waqt khud dhyan rakhein. Sirf `secrets.toml.example` upload karein.)

## C. Streamlit Cloud par deploy
1. https://share.streamlit.io par GitHub se login karein, "Create app" / "New app" dabayein.
2. Repository: stockology-bot | Branch: main | Main file path: **streamlit_app.py**
3. "Advanced settings" kholein:
   - Python version: 3.12 (ya 3.11)
   - **Secrets** box mein ye paste karein (apni values ke saath):
         ANTHROPIC_API_KEY = "sk-ant-..."
         CLAUDE_MODEL = "claude-haiku-5-5"
         APP_PASSCODE = "koi-passcode"
         APP_ADMIN_PASSWORD = "koi-admin-password"
4. Deploy dabayein. 2-5 minute mein app ka link mil jayega (https://....streamlit.app).

## D. Zaroori suraksha (link share karne se pehle)
- `APP_PASSCODE` zaroor rakhein, warna link jiske paas bhi hoga wo aapki API key ka paisa kharch kar sakta hai.
- Anthropic Console mein monthly spend limit laga dein.
- App ko private rakhein / sirf company ke logon ke saath share karein (Streamlit settings -> Sharing).
- Har chat session mein 40 message ki limit pehle se hai (streamlit_app.py mein MAX_MSGS).

## E. Dhyan rakhein
- Tickets Streamlit server ki file mein save hote hain jo app restart par ya redeploy par mit sakti hai.
  Demo ke liye sidebar ke **Admin** (password ke saath) mein ticket list dekh sakte hain.
  Permanent ke liye `TICKET_WEBHOOK` (Google Sheet / Zoho) secret mein daalein.
- Kuch der koi use na kare to free app "so jata hai"; pehli baar kholne par jagne mein thoda time lagta hai.
  Meeting se 5 minute pehle link khol kar check kar lein.
- Streamlit demo ke liye bahut accha hai. Asli website par chat bubble lagane ke liye FastAPI backend (app.py)
  + widget (widget/index.html) wala tareeka use karein.
