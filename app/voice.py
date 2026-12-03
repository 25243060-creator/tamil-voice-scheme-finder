"""Sarvam AI speech-to-text and text-to-speech (plain REST calls)."""
import os

import requests
from dotenv import load_dotenv

load_dotenv()
BASE = "https://api.sarvam.ai"


def _key():
    return {"api-subscription-key": os.environ["SARVAM_API_KEY"]}


def speech_to_text(audio_bytes, filename="audio.wav"):
    """Tamil / Tanglish speech -> text."""
    data = {"model": os.getenv("SARVAM_STT_MODEL", "saaras:v4"), "mode": "transcribe"}
    lang = os.getenv("SARVAM_STT_LANG")          # optional, e.g. ta-IN
    if lang:
        data["language_code"] = lang
    r = requests.post(f"{BASE}/speech-to-text", headers=_key(), data=data,
                      files={"file": (filename, audio_bytes, "audio/wav")}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"Sarvam STT {r.status_code}: {r.text[:300]}")
    return (r.json().get("transcript") or "").strip()


def text_to_speech(text):
    """Tamil text -> base64 wav audio string."""
    payload = {
        "text": text[:2400],
        "language_code": "ta-IN",
        "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
        "speaker": os.getenv("SARVAM_TTS_SPEAKER", "ishita"),
    }
    r = requests.post(f"{BASE}/text-to-speech", headers={**_key(), "Content-Type": "application/json"},
                      json=payload, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"Sarvam TTS {r.status_code}: {r.text[:300]}")
    return "".join(r.json()["audios"])
