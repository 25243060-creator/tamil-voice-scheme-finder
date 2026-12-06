# Tamil Voice Scheme Finder

**Homingo Hackathon Edition 01 · Track: LLM apps · Statement C2: Voice is the interface · Team NOVANEC**

Talk to it in Tamil. It asks a few simple questions, finds the government schemes you qualify for, and tells you in Tamil what you get, which documents to carry and where to apply. No app store, no forms, no English needed.

**Demo video:** https://drive.google.com/file/d/13M4EJLO3\_ME-iB1X6\_sOQyXANJKbxop8/view?usp=drive\_link

## The problem

Many people in Tamil Nadu miss schemes they are entitled to (pensions, PM-KISAN, scholarships, health insurance) because the rules sit on English websites and in forms. Asking at an office costs a day's wage, and middlemen charge for the answer. People would rather talk than type, and most do not read English.

## What it does

1. The user taps the mic and speaks in Tamil (or Tanglish).
2. **Sarvam AI** converts the speech to text.
3. An LLM (**Groq, gpt-oss-120b**) pulls out the facts (age, work, income, land, community...) from what was said and the app asks the next missing question in Tamil.
4. A **rule engine written in Python** checks those facts against the eligibility rules of 10 schemes. The LLM never decides who is eligible, so the same facts always give the same answer.
5. The LLM writes a short spoken Tamil answer using only the verified scheme data, **Sarvam Bulbul** reads it aloud, and the screen shows a card per scheme with the benefit, documents, how to apply and the official source link.

```
mic -> Sarvam STT -> LLM extracts facts -> rule engine (10 schemes) -> LLM writes Tamil answer -> Sarvam TTS -> speaker
                          ^                      |
                          +---- next question <--+
```

## Schemes covered (10)

PM-KISAN · Kalaignar Magalir Urimai Thogai · Old Age Pension · Destitute Widow Pension · PM Vishwakarma · Post-Matric Scholarship · PM Awas Yojana · CMCHIS health insurance · PM Ujjwala · PM Mudra

Every scheme in `data/schemes.json` has eligibility rules, documents, how to apply, an official source link and a `last\_checked` date.

## Accuracy (measured, not just demonstrated)

`python run\_eval.py` runs 50 test cases through the real pipeline. Each case is a Tanglish description of a person (paati, farmer, artisan, student, small business woman, people who qualify for nothing) and the schemes that person should get. All 10 schemes appear in the expected answers, and 7 cases are people who qualify for nothing.

|Metric|First run|After fixing the extraction prompt|
|-|-|-|
|Cases where the scheme list was exactly right|35 / 50 (70%)|**49 / 50 (98%)**|
|Wrong schemes shown (person does not qualify)|2|**0**|
|Schemes missed (person qualifies, not shown)|14|**1**|
|Facts (age, income, land...) extracted correctly|91.7%|**99.8%**|

What went wrong in the first run: the LLM skipped small yes/no facts such as "owns farm land" and "has a small business", so PM-KISAN and PM Mudra were missed in almost every farmer and shop case. We added Tanglish phrase rules to the extraction prompt (for example "sondha nilam irukku" means owns land) and a retry when the model returns nothing. The one remaining miss is a widow case where Widow Pension was not shown. The raw results are in `eval\_results.json`.

How to read these numbers (please do):

* The test checks the language-understanding step (Tanglish sentence to facts) and the rule engine together. Expected schemes come from the true profile of each test person run through the rule engine, and the rules were written from the official scheme pages in `data/schemes.json`.
* The test sentences were written by us in a fixed style, and the prompt was tuned after seeing the first run on the same 50 cases. Real speech is messier, so expect lower accuracy on unseen speakers. Speech-to-text accuracy is not measured here; the demo video shows real speech.

## Run it

```bash
git clone https://github.com/25243060-creator/tamil-voice-scheme-finder.git
cd tamil-voice-scheme-finder
python -m venv venv
venv\\Scripts\\activate          # Windows  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # then put your keys in .env
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` in Chrome and tap the mic. Keys needed: `GROQ\_API\_KEY` (free) and `SARVAM\_API\_KEY`. If the mic does not work there is a text box as a backup.

## Project structure

```
app/main.py        FastAPI: /voice (mic audio in, Tamil speech out), /chat (text), /reset
app/voice.py       Sarvam speech-to-text and text-to-speech
app/llm.py         LLM calls: extract facts from speech, write the spoken answer
app/matcher.py     Rule engine: eligibility rules for the 10 schemes + question order
app/questions.py   Questions in Tamil
app/static/        Mic web page with scheme cards
data/schemes.json  Scheme data with official sources
run\_eval.py        50-case accuracy test      eval\_cases.json  the test cases
tests\_matcher.py   Quick rule-engine check
```

## Limitations (honest)

* 10 schemes only. Amounts and limits change (for example, the new state government has said the Magalir Urimai scheme may be restructured), so every card tells the user to confirm at the e-Sevai centre or the official site.
* A few facts (income tax, vehicle, government job in the family) are assumed "no" instead of asked, to keep the call short.
* Sessions live in memory, and there is no phone number yet: it runs as a web page.
* Results are guidance, not an application. Final eligibility is decided by the department.

## Who would use it and where it can grow

* **NGOs, panchayats and CSC / e-Sevai centres** that today answer the same scheme questions all day.
* **Banks and insurers** that need to tell customers which schemes apply.
* Next: a phone number people can call (IVR) so no smartphone is needed, a WhatsApp summary of documents to carry, more languages (Sarvam supports 11), more schemes and live checks against official portals.

## Team NOVANEC

Nishanthini M (captain) · Tanisha Rayyan S · Sailaja M

Built with Sarvam AI (speech), Groq (LLM), FastAPI and plain JavaScript.

