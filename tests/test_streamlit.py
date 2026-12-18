"""Headless UI test of the Streamlit app with a fake Claude. Run: python tests/test_streamlit.py"""
import json, os, pathlib, sys
ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ["ANTHROPIC_API_KEY"] = "test"
import app as core
from streamlit.testing.v1 import AppTest

def fake(system, user, max_tokens=700):
    if "triage step" in system:
        m = user.split("<customer_message>")[-1].split("</customer_message>")[0].lower()
        if "otp" in m: return json.dumps({"intent":"issue","category":"App & Login","priority":"Normal","search_query":"otp fix","summary":"otp issue"})
        return json.dumps({"intent":"faq","category":"Account & KYC","priority":"Normal","search_query":"close account closure steps","summary":m})
    ids = [p.split('"')[0] for p in user.split('<context id="')[1:]]
    return json.dumps({"answered": True, "is_fix": False, "reply": "FAKE: see steps", "sources": ids[:1]})
core.ask_llm = fake

at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()
assert not at.exception, at.exception
assert [b.label for b in at.button][:2] == ["हिन्दी", "English"], [b.label for b in at.button]
at.button[1].click().run()                                   # choose English
assert "Stockology AI assistant" in at.chat_message[0].markdown[0].value
at.chat_input[0].set_value("how do I close my account").run()
assert any("FAKE" in m.markdown[0].value for m in at.chat_message), "no bot reply"
at.chat_input[0].set_value("my money deducted urgent").run()  # urgent -> form
assert len(at.text_input) == 2, "ticket form missing"
at.text_input[0].set_value("Ravi"); at.text_input[1].set_value("12345"); [b for b in at.button if b.label == "Create ticket"][0].click().run()
assert at.error, "bad phone should show error"
at.text_input[1].set_value("9876543210"); [b for b in at.button if b.label == "Create ticket"][0].click().run()
assert any("created" in m.markdown[0].value for m in at.chat_message), [m.markdown[0].value for m in at.chat_message][-1]
assert not at.exception
rows = core.read_tickets(); assert rows and rows[-1]["priority"] == "High"
os.remove(core.TICKET_FILE)
print("STREAMLIT UI OK")
