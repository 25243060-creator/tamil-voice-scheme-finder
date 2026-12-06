import re
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import llm, matcher, voice
from app.questions import NOT_UNDERSTOOD_TA, QUESTIONS_TA

app = FastAPI(title="Tamil Voice Scheme Finder")
SESSIONS = {}   # session_id -> {"profile": {}, "asked": None}; in-memory is fine for a demo
STATIC = Path(__file__).parent / "static"


# Plain yes/no answers are handled directly (instant, and never mis-heard by the LLM).
YES_WORDS = {"ஆமாம்", "ஆம்", "ஆமா", "ஆமாங்க", "aama", "aam", "ama", "yes", "yeah"}
NO_WORDS = {"இல்லை", "இல்ல", "இல்லைங்க", "illa", "illai", "ila", "no"}
BOOL_FIELDS = {"is_family_head", "owns_land", "studying_after_class_10", "has_business",
               "has_pucca_house", "has_lpg", "is_bpl", "has_govt_pension"}


def quick_yes_no(message, field):
    if field not in BOOL_FIELDS:
        return None
    word = re.sub(r"[^\w\u0B80-\u0BFF]+", "", message).lower()
    if word in YES_WORDS:
        return True
    if word in NO_WORDS:
        return False
    return None


def handle_turn(session_id, message):
    """One conversation turn: understand -> ask next question OR give the answer."""
    s = SESSIONS.setdefault(session_id, {"profile": {}, "asked": None})

    quick = quick_yes_no(message, s["asked"])
    if quick is not None:
        found = {s["asked"]: quick}
    else:
        found = llm.extract_profile(message, s["asked"], s["profile"])
    s["profile"].update({k: v for k, v in found.items() if v is not None})

    field = matcher.next_field(s["profile"])
    if field:
        s["asked"] = field
        return {"reply": QUESTIONS_TA[field], "done": False, "profile": s["profile"]}

    matches = matcher.match_all(s["profile"])
    reply = llm.compose_answer(s["profile"], matches)
    s["asked"] = None
    return {"reply": reply, "done": True, "profile": s["profile"],
            "matches": [m for m in matches if m["status"] != "not_eligible"]}


class ChatIn(BaseModel):
    session_id: str
    message: str


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "schemes": len(matcher.SCHEMES)}


@app.post("/chat")
def chat(body: ChatIn):
    return handle_turn(body.session_id, body.message)


@app.post("/voice")
async def voice_turn(session_id: str = Form(...), file: UploadFile = File(...)):
    """Mic audio in -> Tamil speech out."""
    audio = await file.read()
    try:
        transcript = voice.speech_to_text(audio, file.filename or "audio.wav")
    except Exception as e:
        return {"error": f"speech-to-text failed: {e}"}

    if not transcript:
        result = {"reply": NOT_UNDERSTOOD_TA, "done": False,
                  "profile": SESSIONS.get(session_id, {}).get("profile", {})}
    else:
        result = handle_turn(session_id, transcript)

    result["transcript"] = transcript
    try:
        result["audio_b64"] = voice.text_to_speech(result["reply"])
    except Exception as e:
        result["tts_error"] = str(e)          # still show the text if TTS fails
    return result


@app.post("/reset/{session_id}")
def reset(session_id: str):
    SESSIONS.pop(session_id, None)
    return {"ok": True}
