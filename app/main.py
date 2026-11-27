from fastapi import FastAPI
from pydantic import BaseModel

from app import llm, matcher

app = FastAPI(title="Tamil Voice Scheme Finder")
SESSIONS = {}   # session_id -> {"profile": {}, "asked": None}; in-memory is fine for a demo


class ChatIn(BaseModel):
    session_id: str
    message: str


@app.get("/health")
def health():
    return {"ok": True, "schemes": len(matcher.SCHEMES)}


@app.post("/chat")
def chat(body: ChatIn):
    s = SESSIONS.setdefault(body.session_id, {"profile": {}, "asked": None})

    # 1) understand what the user said and update the profile
    found = llm.extract_profile(body.message, s["asked"], s["profile"])
    s["profile"].update({k: v for k, v in found.items() if v is not None})

    # 2) still missing something important? ask the next question
    field = matcher.next_field(s["profile"])
    if field:
        s["asked"] = field
        return {"reply": llm.ask_in_tamil(field), "done": False, "profile": s["profile"]}

    # 3) enough info: match with rules, then explain in Tamil
    matches = matcher.match_all(s["profile"])
    reply = llm.compose_answer(s["profile"], matches)
    s["asked"] = None
    return {"reply": reply, "done": True, "profile": s["profile"],
            "matches": [m for m in matches if m["status"] != "not_eligible"]}


@app.post("/reset/{session_id}")
def reset(session_id: str):
    SESSIONS.pop(session_id, None)
    return {"ok": True}
